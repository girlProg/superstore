"""The Paystack callback and webhook: a payment counts only once Paystack verifies it."""

import hashlib
import hmac
import json

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.checkout import paystack
from apps.checkout.models import OrderStatus, PaymentMethod
from apps.checkout.tests.factories import OrderFactory

pytestmark = pytest.mark.django_db


def test_the_callback_redirects_to_the_order_page(monkeypatch: pytest.MonkeyPatch) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK, status=OrderStatus.AWAITING_PAYMENT
    )
    order.paystack_reference = "ref-1"
    order.save(update_fields=["paystack_reference"])
    monkeypatch.setattr(
        paystack,
        "verify_transaction",
        lambda _reference: paystack.Verified(
            reference="ref-1", successful=True, amount=order.subtotal, currency="NGN"
        ),
    )

    response = APIClient().get("/api/v1/payments/paystack/callback/", {"reference": "ref-1"})

    assert response.status_code == 302
    assert response["Location"].endswith(f"/orders/{order.id}/")
    order.refresh_from_db()
    assert order.status == OrderStatus.PAID


@override_settings(PAYSTACK_SECRET_KEY="sk_test_secret")
def test_the_webhook_is_refused_without_a_valid_signature() -> None:
    body = {"event": "charge.success", "data": {"reference": "ref-1"}}

    response = APIClient().post(
        "/api/v1/payments/paystack/webhook/",
        data=json.dumps(body),
        content_type="application/json",
        headers={"x-paystack-signature": "not-the-right-signature"},
    )

    assert response.status_code == 401


@override_settings(PAYSTACK_SECRET_KEY="sk_test_secret")
def test_the_webhook_ignores_an_event_it_does_not_act_on() -> None:
    body = json.dumps({"event": "charge.failed", "data": {"reference": "ref-1"}}).encode()
    signature = hmac.new(b"sk_test_secret", body, hashlib.sha512).hexdigest()

    response = APIClient().post(
        "/api/v1/payments/paystack/webhook/",
        data=body,
        content_type="application/json",
        headers={"x-paystack-signature": signature},
    )

    assert response.status_code == 200


@override_settings(PAYSTACK_SECRET_KEY="sk_test_secret")
def test_the_webhook_marks_the_order_paid_when_signed_correctly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK, status=OrderStatus.AWAITING_PAYMENT
    )
    order.paystack_reference = "ref-1"
    order.save(update_fields=["paystack_reference"])
    monkeypatch.setattr(
        paystack,
        "verify_transaction",
        lambda _reference: paystack.Verified(
            reference="ref-1", successful=True, amount=order.subtotal, currency="NGN"
        ),
    )
    body = json.dumps({"event": "charge.success", "data": {"reference": "ref-1"}}).encode()
    signature = hmac.new(b"sk_test_secret", body, hashlib.sha512).hexdigest()

    response = APIClient().post(
        "/api/v1/payments/paystack/webhook/",
        data=body,
        content_type="application/json",
        headers={"x-paystack-signature": signature},
    )

    assert response.status_code == 200
    order.refresh_from_db()
    assert order.status == OrderStatus.PAID
