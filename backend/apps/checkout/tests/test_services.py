from decimal import Decimal

import pytest
from django.core import mail

from apps.checkout import paystack, services
from apps.checkout.models import FulfilmentMode, OrderStatus, PaymentMethod
from apps.checkout.tests.factories import OrderFactory, OrderItemFactory

pytestmark = pytest.mark.django_db

BASE_URL = "https://shop.example.test"


def test_confirming_an_order_totals_only_the_available_items() -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST,
        payment_method=PaymentMethod.BANK_TRANSFER,
        customer_email="customer@example.test",
        status=OrderStatus.AWAITING_CONFIRMATION,
    )
    OrderItemFactory.create(order=order, unit_price=Decimal("500.00"), quantity=2)
    missing = OrderItemFactory.create(order=order, unit_price=Decimal("300.00"), quantity=1)
    missing.is_available = False
    missing.save()

    services.confirm_order(order, base_url=BASE_URL)

    order.refresh_from_db()
    assert order.status == OrderStatus.AWAITING_PAYMENT
    assert order.confirmed_total == Decimal("1000.00")
    assert len(mail.outbox) == 1
    assert "1,000.00" in mail.outbox[0].body


def test_confirming_an_order_twice_is_refused() -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST,
        customer_email="customer@example.test",
        status=OrderStatus.AWAITING_PAYMENT,
    )

    with pytest.raises(services.CheckoutError):
        services.confirm_order(order, base_url=BASE_URL)


def test_confirming_a_paystack_order_initializes_a_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST,
        payment_method=PaymentMethod.PAYSTACK,
        customer_email="customer@example.test",
        status=OrderStatus.AWAITING_CONFIRMATION,
    )
    OrderItemFactory.create(order=order, unit_price=Decimal("250.00"), quantity=1)
    monkeypatch.setattr(
        paystack,
        "initialize_transaction",
        lambda **_kwargs: paystack.Initialized(
            reference="ref-1", authorization_url="https://pay.example/1"
        ),
    )

    services.confirm_order(order, base_url=BASE_URL)

    order.refresh_from_db()
    assert order.paystack_authorization_url == "https://pay.example/1"
    assert "https://pay.example/1" in mail.outbox[0].body


def test_marking_a_transfer_received_pays_the_order() -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.BANK_TRANSFER, status=OrderStatus.AWAITING_PAYMENT
    )

    services.mark_transfer_received(order)

    order.refresh_from_db()
    assert order.status == OrderStatus.PAID
    assert order.paid_at is not None


def test_an_already_paid_order_cannot_be_marked_transfer_received_again() -> None:
    order = OrderFactory.create(payment_method=PaymentMethod.BANK_TRANSFER, status=OrderStatus.PAID)

    with pytest.raises(services.CheckoutError):
        services.mark_transfer_received(order)


def test_a_paystack_order_cannot_be_marked_transfer_received() -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK, status=OrderStatus.AWAITING_PAYMENT
    )

    with pytest.raises(services.CheckoutError):
        services.mark_transfer_received(order)


def test_verify_and_mark_paid_checks_with_paystack_before_marking_paid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK,
        status=OrderStatus.AWAITING_PAYMENT,
        subtotal=Decimal("1000.00"),
    )
    order.paystack_reference = "ref-1"
    order.save(update_fields=["paystack_reference"])
    monkeypatch.setattr(
        paystack,
        "verify_transaction",
        lambda _reference: paystack.Verified(
            reference="ref-1", successful=True, amount=Decimal("1000.00"), currency="NGN"
        ),
    )

    paid = services.verify_and_mark_paid("ref-1")

    assert paid is not None
    assert paid.status == OrderStatus.PAID


def test_verify_and_mark_paid_leaves_a_failed_payment_unpaid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK,
        status=OrderStatus.AWAITING_PAYMENT,
        subtotal=Decimal("1000.00"),
    )
    order.paystack_reference = "ref-1"
    order.save(update_fields=["paystack_reference"])
    monkeypatch.setattr(
        paystack,
        "verify_transaction",
        lambda _reference: paystack.Verified(
            reference="ref-1", successful=False, amount=Decimal("1000.00"), currency="NGN"
        ),
    )

    services.verify_and_mark_paid("ref-1")

    order.refresh_from_db()
    assert order.status == OrderStatus.AWAITING_PAYMENT


def test_verify_and_mark_paid_is_safe_to_call_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK,
        status=OrderStatus.PAID,
        subtotal=Decimal("1000.00"),
    )
    order.paystack_reference = "ref-1"
    order.save(update_fields=["paystack_reference"])
    calls: list[str] = []
    monkeypatch.setattr(paystack, "verify_transaction", calls.append)

    services.verify_and_mark_paid("ref-1")

    assert calls == []


def test_verify_and_mark_paid_for_an_unknown_reference_does_nothing() -> None:
    assert services.verify_and_mark_paid("no-such-reference") is None
