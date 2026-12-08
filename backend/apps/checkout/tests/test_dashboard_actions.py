"""Staff confirm a Confirm first order item by item and mark a transfer received."""

from decimal import Decimal

import pytest
from django.test import Client

from apps.accounts.tests.factories import UserFactory
from apps.checkout.models import FulfilmentMode, OrderStatus, PaymentMethod
from apps.checkout.tests.factories import OrderFactory, OrderItemFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client(client: Client) -> Client:
    client.force_login(UserFactory.create(is_superuser=True))
    return client


def test_marking_an_item_needs_staff(client: Client) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST, status=OrderStatus.AWAITING_CONFIRMATION
    )
    item = OrderItemFactory.create(order=order)

    response = client.patch(
        f"/api/v1/orders/{order.id}/items/{item.id}/",
        {"is_available": False},
        content_type="application/json",
    )

    assert response.status_code in (401, 403)


def test_staff_mark_an_item_missing(staff_client: Client) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST, status=OrderStatus.AWAITING_CONFIRMATION
    )
    item = OrderItemFactory.create(order=order)

    response = staff_client.patch(
        f"/api/v1/orders/{order.id}/items/{item.id}/",
        {"is_available": False},
        content_type="application/json",
    )

    assert response.status_code == 200, response.content
    item.refresh_from_db()
    assert item.is_available is False


def test_an_item_cannot_be_marked_once_the_order_is_confirmed(staff_client: Client) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST, status=OrderStatus.AWAITING_PAYMENT
    )
    item = OrderItemFactory.create(order=order)

    response = staff_client.patch(
        f"/api/v1/orders/{order.id}/items/{item.id}/",
        {"is_available": False},
        content_type="application/json",
    )

    assert response.status_code == 400, response.content


def test_staff_confirm_an_order(staff_client: Client) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST,
        customer_email="customer@example.test",
        status=OrderStatus.AWAITING_CONFIRMATION,
    )
    OrderItemFactory.create(order=order, unit_price=Decimal("500.00"), quantity=1)

    response = staff_client.post(f"/api/v1/orders/{order.id}/confirm/")

    assert response.status_code == 200, response.content
    assert response.json()["status"] == OrderStatus.AWAITING_PAYMENT


def test_staff_mark_a_transfer_received(staff_client: Client) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.BANK_TRANSFER, status=OrderStatus.AWAITING_PAYMENT
    )

    response = staff_client.post(f"/api/v1/orders/{order.id}/transfer-received/")

    assert response.status_code == 200, response.content
    assert response.json()["status"] == OrderStatus.PAID


def test_confirming_an_order_that_is_not_awaiting_confirmation_is_refused(
    staff_client: Client,
) -> None:
    order = OrderFactory.create(
        fulfilment_mode=FulfilmentMode.CONFIRM_FIRST, status=OrderStatus.AWAITING_PAYMENT
    )

    response = staff_client.post(f"/api/v1/orders/{order.id}/confirm/")

    assert response.status_code == 400, response.content


def test_marking_a_paystack_order_transfer_received_is_refused(staff_client: Client) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.PAYSTACK, status=OrderStatus.AWAITING_PAYMENT
    )

    response = staff_client.post(f"/api/v1/orders/{order.id}/transfer-received/")

    assert response.status_code == 400, response.content


def test_marking_a_transfer_received_needs_staff(client: Client) -> None:
    order = OrderFactory.create(
        payment_method=PaymentMethod.BANK_TRANSFER, status=OrderStatus.AWAITING_PAYMENT
    )

    response = client.post(f"/api/v1/orders/{order.id}/transfer-received/")

    assert response.status_code in (401, 403)


def test_the_order_list_needs_staff(client: Client) -> None:
    response = client.get("/api/v1/orders/")

    assert response.status_code in (401, 403)


def test_staff_list_orders_by_status(staff_client: Client) -> None:
    OrderFactory.create(status=OrderStatus.AWAITING_PAYMENT)
    OrderFactory.create(status=OrderStatus.PAID)

    response = staff_client.get("/api/v1/orders/", {"status": "paid"})

    assert response.status_code == 200, response.content
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == OrderStatus.PAID
