"""The order's private page: reached only by knowing its id, shown at checkout and in email."""

import pytest
from rest_framework.test import APIClient

from apps.checkout.models import OrderStatus, PaymentMethod
from apps.checkout.tests.factories import OrderFactory, OrderItemFactory

pytestmark = pytest.mark.django_db


def test_the_order_page_needs_no_sign_in() -> None:
    order = OrderFactory.create()
    OrderItemFactory.create(order=order)

    response = APIClient().get(f"/api/v1/orders/{order.id}/")

    assert response.status_code == 200, response.content
    assert response.json()["number"] == order.number


def test_an_unknown_order_id_is_not_found() -> None:
    response = APIClient().get("/api/v1/orders/0199b000-0000-7000-8000-000000000000/")

    assert response.status_code == 404


def test_bank_details_show_only_once_awaiting_payment_or_paid() -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.BANK_TRANSFER, status=OrderStatus.AWAITING_CONFIRMATION
    )

    response = APIClient().get(f"/api/v1/orders/{order.id}/")

    assert response.json()["bank_transfer"] is None
