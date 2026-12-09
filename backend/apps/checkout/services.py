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
from apps.checkout.models import Fulfilment, Order, OrderItem, OrderStatus, PaymentMethod
from apps.store.models import StoreSettings


class CheckoutError(Exception):
    """The order could not be placed, confirmed or paid as asked."""


def store_settings() -> StoreSettings:
    return StoreSettings.objects.first() or StoreSettings()


def create_order(data: dict[str, Any]) -> Order:
    initial_status = (
        OrderStatus.AWAITING_CONFIRMATION
        if data["fulfilment"] == Fulfilment.CONFIRM_FIRST
        else OrderStatus.AWAITING_PAYMENT
    )
    subtotal = sum(
        (line["product"].price * line["quantity"] for line in data["items"]), start=Decimal(0)
    )

    with transaction.atomic():
        order = Order.objects.create(
            status=initial_status,
            fulfilment=data["fulfilment"],
            payment_method=data["payment_method"],
            customer_phone=data["phone"],
            customer_email=data.get("email", ""),
            street_address=data["address"]["street_address"],
            area=data["address"]["area"],
            landmark=data["address"].get("landmark", ""),
            delivery_date=data["delivery_slot"]["date"],
            delivery_start=data["delivery_slot"]["start"],
            subtotal=subtotal,
        )
        OrderItem.objects.bulk_create(
            OrderItem(
                order=order,
                product=line["product"],
                name=line["product"].name,
                size=line["product"].size,
                price=line["product"].price,
                quantity=line["quantity"],
                missing_item_choice=line["missing_item_choice"],
            )
            for line in data["items"]
        )

    if order.fulfilment == Fulfilment.PAY_NOW and order.payment_method == PaymentMethod.PAYSTACK:
        try:
            _initialize_payment(order, amount=order.subtotal)
        except paystack.PaystackError as error:
            # No way to pay, so no order: a retry must not leave a duplicate behind.
            order.delete()
            message = "Paystack could not start the payment. Try again, or pay by bank transfer."
            raise CheckoutError(message) from error
    return order


def _initialize_payment(order: Order, *, amount: Decimal) -> None:
    # Paystack's API requires an email even when the ticket does not: Pay now asks for
    # none, so a placeholder tied to the order stands in until the owner says otherwise.
    email = order.customer_email or f"order-{order.reference.lower()}@paystack.invalid"
    initialized = paystack.initialize_transaction(
        email=email, amount=amount, reference=order.paystack_reference
    )
    order.paystack_authorization_url = initialized.authorization_url
    order.save(update_fields=["paystack_authorization_url"])


def confirm_order(order: Order) -> Order:
    if order.status != OrderStatus.AWAITING_CONFIRMATION:
        message = "This order is not waiting to be confirmed."
        raise CheckoutError(message)
    if order.items.filter(available__isnull=True).exists():
        message = "Every item must be marked available or missing first."
        raise CheckoutError(message)

    confirmed_total = sum(
        (item.line_total for item in order.items.filter(available=True)), start=Decimal(0)
    )
    try:
        # One step: if Paystack cannot start the payment, the order stays unconfirmed.
        with transaction.atomic():
            order.confirmed_total = confirmed_total
            order.status = OrderStatus.AWAITING_PAYMENT
            order.save(update_fields=["confirmed_total", "status"])
            if order.payment_method == PaymentMethod.PAYSTACK:
                _initialize_payment(order, amount=confirmed_total)
    except paystack.PaystackError as error:
        order.refresh_from_db()
        message = "Paystack could not start the payment. Try confirming again."
        raise CheckoutError(message) from error
    send_confirmed_total_email(order)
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
        order = Order.objects.get(pk=reference)
    except Order.DoesNotExist, ValueError, TypeError:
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


def payment_payload(order: Order) -> dict[str, str] | None:
    if order.status == OrderStatus.AWAITING_CONFIRMATION:
        return None
    if order.payment_method == PaymentMethod.PAYSTACK:
        return {
            "method": PaymentMethod.PAYSTACK,
            "authorization_url": order.paystack_authorization_url,
            "reference": order.paystack_reference,
        }
    store = store_settings()
    return {
        "method": PaymentMethod.BANK_TRANSFER,
        "bank": store.bank_name,
        "account_name": store.bank_account_name,
        "account_number": store.bank_account_number,
        "reference": order.reference,
    }
