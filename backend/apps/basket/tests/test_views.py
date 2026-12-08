"""Unit tests for the basket app, alongside the acceptance tests in ../../../../tests."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.catalog.tests.factories import ProductFactory

pytestmark = pytest.mark.django_db

BASKET = "/api/v1/basket/"


def test_a_missing_product_is_refused() -> None:
    response = APIClient().post(
        BASKET,
        {"items": [{"product": "0199b000-0000-7000-8000-000000000000", "quantity": 1}]},
        format="json",
    )

    assert response.status_code == 400, response.content


def test_items_is_required() -> None:
    response = APIClient().post(BASKET, {}, format="json")

    assert response.status_code == 400, response.content


def test_the_default_choice_is_not_assumed_when_none_is_sent() -> None:
    puffs = ProductFactory.create()

    response = APIClient().post(
        BASKET, {"items": [{"product": str(puffs.pk), "quantity": 1}]}, format="json"
    )

    assert response.status_code == 400, response.content


def test_two_lines_for_the_same_product_are_priced_and_kept_apart() -> None:
    puffs = ProductFactory.create(price=Decimal("100.00"))

    response = APIClient().post(
        BASKET,
        {
            "items": [
                {"product": str(puffs.pk), "quantity": 1, "missing_item_choice": "swap"},
                {"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "refund"},
            ]
        },
        format="json",
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert len(body["items"]) == 2
    assert Decimal(body["subtotal"]) == Decimal("300.00")
