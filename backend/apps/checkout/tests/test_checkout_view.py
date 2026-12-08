"""Unit tests for the checkout endpoint, alongside the acceptance tests in ../../../../tests."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.tests.factories import ProductFactory
from apps.checkout import paystack
from apps.checkout.models import Order, OrderStatus
from apps.checkout.slots import next_full_hour

pytestmark = pytest.mark.django_db

CHECKOUT = "/api/v1/checkout/"


def a_slot() -> str:
    return (next_full_hour(timezone.localtime()) + timedelta(hours=1)).isoformat()


def a_request(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "items": [
            {
                "product": str(ProductFactory.create(price=Decimal("500.00")).pk),
                "quantity": 2,
                "missing_item_choice": "ask",
            }
        ],
        "fulfilment_mode": "pay_now",
        "payment_method": "bank_transfer",
        "phone": "08012345678",
        "address": {"street": "4 Example Street", "area": "Wuse"},
        "delivery_at": a_slot(),
    }
    base.update(overrides)
    return base


def test_items_is_required() -> None:
    response = APIClient().post(CHECKOUT, {**a_request(), "items": []}, format="json")

    assert response.status_code == 400, response.content


def test_confirm_first_without_an_email_is_refused() -> None:
    response = APIClient().post(CHECKOUT, a_request(fulfilment_mode="confirm_first"), format="json")

    assert response.status_code == 400, response.content
    assert "email" in response.json()


def test_a_slot_that_has_already_passed_is_refused() -> None:
    response = APIClient().post(
        CHECKOUT, a_request(delivery_at="2020-01-01T10:00:00Z"), format="json"
    )

    assert response.status_code == 400, response.content


def test_pay_now_by_bank_transfer_is_awaiting_payment_with_the_bank_details() -> None:
    response = APIClient().post(CHECKOUT, a_request(), format="json")

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == OrderStatus.AWAITING_PAYMENT
    assert Decimal(body["subtotal"]) == Decimal("1000.00")
    assert body["bank_transfer"]["reference"] == body["number"]
    assert body["pay_url"] is None


def test_confirm_first_starts_awaiting_confirmation_and_sets_no_bank_details_yet() -> None:
    response = APIClient().post(
        CHECKOUT,
        a_request(fulfilment_mode="confirm_first", email="customer@example.test"),
        format="json",
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == OrderStatus.AWAITING_CONFIRMATION
    assert body["bank_transfer"] is None
    assert body["confirmed_total"] is None


def test_pay_now_by_paystack_initializes_a_transaction(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_initialize(**kwargs: object) -> paystack.Initialized:
        calls.append(kwargs)
        return paystack.Initialized(
            reference="paystack-ref-1", authorization_url="https://pay.example/1"
        )

    monkeypatch.setattr(paystack, "initialize_transaction", fake_initialize)

    response = APIClient().post(CHECKOUT, a_request(payment_method="paystack"), format="json")

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["pay_url"] == "https://pay.example/1"
    assert calls[0]["amount"] == Decimal("1000.00")
    order = Order.objects.get(pk=body["id"])
    assert order.paystack_reference == "paystack-ref-1"


def test_pay_now_by_paystack_with_no_email_uses_a_placeholder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    emails: list[str] = []

    def fake_initialize(**kwargs: str) -> paystack.Initialized:
        emails.append(kwargs["email"])
        return paystack.Initialized(reference="ref", authorization_url="https://pay.example")

    monkeypatch.setattr(paystack, "initialize_transaction", fake_initialize)

    response = APIClient().post(CHECKOUT, a_request(payment_method="paystack"), format="json")

    assert response.status_code == 201, response.content
    assert "@" in emails[0]


def test_the_order_total_never_trusts_the_phone() -> None:
    puffs = ProductFactory.create(price=Decimal("500.00"))

    response = APIClient().post(
        CHECKOUT,
        a_request(items=[{"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "ask"}]),
        format="json",
    )

    assert response.status_code == 201, response.content
    assert Decimal(response.json()["subtotal"]) == Decimal("1000.00")
