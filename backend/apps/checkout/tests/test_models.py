from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.checkout.tests.factories import OrderFactory, OrderItemFactory

pytestmark = pytest.mark.django_db


def test_an_order_is_given_a_short_number() -> None:
    order = OrderFactory.create()

    assert len(order.number) == 6
    assert str(order) == order.number


def test_two_orders_never_share_a_number(monkeypatch: pytest.MonkeyPatch) -> None:
    taken = iter(["AAAAAA", "AAAAAA", "BBBBBB"])
    monkeypatch.setattr("apps.checkout.models.random_order_number", lambda: next(taken))

    first = OrderFactory.create()
    second = OrderFactory.create()

    assert {first.number, second.number} == {"AAAAAA", "BBBBBB"}


def test_the_total_is_the_subtotal_until_confirmed() -> None:
    order = OrderFactory.create(subtotal=Decimal("500.00"))

    assert order.total == Decimal("500.00")

    order.confirmed_total = Decimal("450.00")

    assert order.total == Decimal("450.00")


def test_an_order_item_s_line_total() -> None:
    item = OrderItemFactory.create(unit_price=Decimal("250.00"), quantity=3)

    assert str(item) == "3 x " + item.name
    assert item.line_total == Decimal("750.00")


def test_a_zero_quantity_order_item_is_refused() -> None:
    with pytest.raises(IntegrityError):
        OrderItemFactory.create(quantity=0)
