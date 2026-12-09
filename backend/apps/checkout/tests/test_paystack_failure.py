"""A Paystack failure must neither crash checkout nor leave a half-made order behind."""

from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product
from apps.checkout import paystack
from apps.checkout.models import Order, OrderStatus

pytestmark = pytest.mark.django_db

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _fails(**_kwargs: object) -> None:
    message = "Paystack answered 403: error code: 1010"
    raise paystack.PaystackError(message)


@pytest.fixture
def staff() -> APIClient:
    """A manager, after opening the store all day so a delivery slot is always offered."""
    client = APIClient()
    client.force_login(
        User.objects.create_superuser(
            "paystack.failure@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    hours = {"opens": "00:00", "closes": "23:59"}
    week = dict.fromkeys(DAYS, hours)
    response = client.patch("/api/v1/store/", {"opening_hours": week}, format="json")
    assert response.status_code == 200, response.content
    return client


@pytest.fixture
def rice() -> Product:
    category = Category.objects.create(name="Grains")
    return Product.objects.create(
        name="Rice", category=category, size="5 kg", price=Decimal("9500.00"), stock_level=4
    )


def _place(client: APIClient, rice: Product, **changed: object) -> Any:  # noqa: ANN401
    slot = client.get("/api/v1/delivery-slots/").json()["slots"][-1]
    body = {
        "items": [{"product": str(rice.pk), "quantity": 1, "missing_item_choice": "swap"}],
        "phone": "+2348012345678",
        "address": {"street_address": "1 Generated Road", "area": "Wuse 2", "landmark": ""},
        "delivery_slot": {"date": slot["date"], "start": slot["start"]},
        "fulfilment": "pay_now",
        "payment_method": "paystack",
    } | changed
    return client.post("/api/v1/checkout/", body, format="json")


@pytest.mark.usefixtures("staff")
def test_pay_now_answers_with_a_message_and_keeps_no_order(
    rice: Product, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paystack, "initialize_transaction", _fails)

    response = _place(APIClient(), rice)

    assert response.status_code == 502, response.content
    assert "bank transfer" in response.json()["detail"]
    assert Order.objects.count() == 0


def test_confirming_leaves_the_order_unconfirmed(
    staff: APIClient, rice: Product, monkeypatch: pytest.MonkeyPatch
) -> None:
    placed = _place(APIClient(), rice, fulfilment="confirm_first", email="a@example.test")
    assert placed.status_code == 201, placed.content
    order = Order.objects.get()
    order.items.update(available=True)
    monkeypatch.setattr(paystack, "initialize_transaction", _fails)

    response = staff.post(f"/api/v1/staff/orders/{order.pk}/confirm/")

    assert response.status_code == 400, response.content
    order.refresh_from_db()
    assert order.status == OrderStatus.AWAITING_CONFIRMATION
    assert order.confirmed_total is None
