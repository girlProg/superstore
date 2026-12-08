"""Turning a priced basket into an order, and moving it through its statuses.

Every amount here is worked out from `Product.price` at the moment it is needed, never
read back from whatever the phone sent.
"""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.checkout import paystack
from apps.checkout.emails import send_confirmed_total_email
from apps.checkout.models import FulfilmentMode, Order, OrderItem, OrderStatus, PaymentMethod
from apps.checkout.slots import SlotError, validate_slot
from apps.store.models import StoreSettings


class CheckoutError(Exception):
    """The order could not be placed as asked."""


def _store() -> StoreSettings:
    return StoreSettings.objects.first() or StoreSettings()


def _order_url(order: Order, *, base_url: str) -> str:
    return f"{base_url}/orders/{order.id}/"


def create_order(data: dict[str, Any], *, base_url: str) -> Order:
    try:
        validate_slot(data["delivery_at"], _store())
    except SlotError as error:
        raise CheckoutError(str(error)) from error

    initial_status = (
        OrderStatus.AWAITING_CONFIRMATION
        if data["fulfilment_mode"] == FulfilmentMode.CONFIRM_FIRST
        else OrderStatus.AWAITING_PAYMENT
    )
    subtotal = sum(
        (line["product"].price * line["quantity"] for line in data["items"]), start=Decimal(0)
    )

    with transaction.atomic():
        order = Order.objects.create(
            status=initial_status,
            fulfilment_mode=data["fulfilment_mode"],
            payment_method=data["payment_method"],
            customer_phone=data["phone"],
            customer_email=data.get("email", ""),
            address_street=data["address"]["street"],
            address_area=data["address"]["area"],
            address_landmark=data["address"].get("landmark", ""),
            delivery_at=data["delivery_at"],
            subtotal=subtotal,
        )
        OrderItem.objects.bulk_create(
            OrderItem(
                order=order,
                product=line["product"],
                name=line["product"].name,
                size=line["product"].size,
                unit_price=line["product"].price,
                quantity=line["quantity"],
                missing_item_choice=line["missing_item_choice"],
            )
            for line in data["items"]
        )

    if (
        order.fulfilment_mode == FulfilmentMode.PAY_NOW
        and order.payment_method == PaymentMethod.PAYSTACK
    ):
        _initialize_payment(order, amount=order.subtotal, base_url=base_url)
    return order


def _initialize_payment(order: Order, *, amount: Decimal, base_url: str) -> None:
    # Paystack's API requires an email even when the ticket does not: Pay now asks for
    # none, so a placeholder tied to the order stands in until the owner says otherwise.
    email = order.customer_email or f"order-{order.number.lower()}@paystack.invalid"
    initialized = paystack.initialize_transaction(
        email=email,
        amount=amount,
        reference=f"superstore-{order.id}",
        callback_url=f"{base_url}/api/v1/payments/paystack/callback/",
    )
    order.paystack_reference = initialized.reference
    order.paystack_authorization_url = initialized.authorization_url
    order.save(update_fields=["paystack_reference", "paystack_authorization_url"])


def confirm_order(order: Order, *, base_url: str) -> Order:
    if order.status != OrderStatus.AWAITING_CONFIRMATION:
        message = "This order has already been confirmed."
        raise CheckoutError(message)
    confirmed_total = sum(
        (item.line_total for item in order.items.filter(is_available=True)), start=Decimal(0)
    )
    order.confirmed_total = confirmed_total
    order.status = OrderStatus.AWAITING_PAYMENT
    order.save(update_fields=["confirmed_total", "status"])

    if order.payment_method == PaymentMethod.PAYSTACK:
        _initialize_payment(order, amount=confirmed_total, base_url=base_url)
    send_confirmed_total_email(order, order_url=_order_url(order, base_url=base_url))
    return order


def mark_transfer_received(order: Order) -> Order:
    if order.payment_method != PaymentMethod.BANK_TRANSFER:
        message = "This order is not paid by bank transfer."
        raise CheckoutError(message)
    if order.status != OrderStatus.AWAITING_PAYMENT:
        message = "This order is not waiting to be paid."
        raise CheckoutError(message)
    order.status = OrderStatus.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])
    return order


def verify_and_mark_paid(reference: str) -> Order | None:
    """Ask Paystack itself whether `reference` paid, and mark the order paid if so.

    Safe to call more than once: an already-paid order, or a reference that matches no
    order, is left alone.
    """
    try:
        order = Order.objects.get(paystack_reference=reference)
    except Order.DoesNotExist:
        return None
    if order.status == OrderStatus.PAID:
        return order
    verified = paystack.verify_transaction(reference)
    if not verified.successful or verified.amount != order.total:
        return order
    order.status = OrderStatus.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])
    return order
