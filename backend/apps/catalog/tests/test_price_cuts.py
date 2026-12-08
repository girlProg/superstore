"""FR-12: price cuts with the old price struck through, as the shelf shows them."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Product
from apps.catalog.tests.factories import ProductFactory

pytestmark = pytest.mark.django_db


def shown(product: Product) -> dict[str, object]:
    response = APIClient().get(f"/api/v1/products/{product.pk}/")
    assert response.status_code == 200, response.content
    body: dict[str, object] = response.json()
    return body


def test_a_cut_inside_its_dates_shows_the_cut_price_struck_old_price_and_percentage() -> None:
    today = timezone.localdate()
    product = ProductFactory.create(
        price=Decimal("700.00"),
        cut_price=Decimal("525.00"),
        cut_starts=today - timedelta(days=1),
        cut_ends=today + timedelta(days=1),
    )

    body = shown(product)

    assert body["price"] == "700.00"
    assert body["cut_price"] == "525.00"
    assert body["percent_off"] == 25


def test_a_cut_not_yet_started_shows_the_normal_price_only() -> None:
    today = timezone.localdate()
    product = ProductFactory.create(
        price=Decimal("700.00"),
        cut_price=Decimal("525.00"),
        cut_starts=today + timedelta(days=1),
        cut_ends=today + timedelta(days=10),
    )

    body = shown(product)

    assert body["price"] == "700.00"
    assert body["cut_price"] is None
    assert body["percent_off"] is None


def test_a_cut_that_has_ended_shows_the_normal_price_only() -> None:
    today = timezone.localdate()
    product = ProductFactory.create(
        price=Decimal("700.00"),
        cut_price=Decimal("525.00"),
        cut_starts=today - timedelta(days=10),
        cut_ends=today - timedelta(days=1),
    )

    body = shown(product)

    assert body["price"] == "700.00"
    assert body["cut_price"] is None
    assert body["percent_off"] is None


def test_a_product_with_no_cut_shows_the_normal_price_only() -> None:
    body = shown(ProductFactory.create(price=Decimal("700.00")))

    assert body["price"] == "700.00"
    assert body["cut_price"] is None
    assert body["percent_off"] is None
