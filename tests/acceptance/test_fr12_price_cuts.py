"""Acceptance tests for ticket FR-12, price cuts, in board/features.yaml.

The build adds three fields to Product: `cut_price`, `cut_starts` and `cut_ends` (a
decimal and two dates, all three set together or none of them). `price` stays FR-01's
shelf price, unchanged by a cut.

GET /api/v1/products/ and /api/v1/products/<id>/ gain two keys on each product:

- "cut_price": the cut price as a decimal string, but only on a day from `cut_starts`
  to `cut_ends` inclusive, judged by the server's local date (settings.TIME_ZONE, as
  FR-11's banners judge their own dates). Outside that range it is null.
- "percent_off": how much the cut takes off the old price, rounded to the nearest
  whole number, present exactly when "cut_price" is. Null outside the cut's dates.

"price" is always FR-01's old price, never the cut price. A cut price is always more
than zero and less than the old price; this is a model-level rule, checked wherever
Product is validated (the admin included).

These tests are skipped until a product answers with a "cut_price" key.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

PRODUCTS = "/api/v1/products/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


@pytest.fixture
def snacks() -> Category:
    return Category.objects.create(name="Snacks")


def add(category: Category, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(name=name, category=category, **values)


def today() -> date:
    return timezone.localdate()


def cut(product: Product, price: Decimal, *, starts: date, ends: date) -> Product:
    product.cut_price = price
    product.cut_starts = starts
    product.cut_ends = ends
    product.save()
    return product


def get(client: APIClient, address: str) -> dict:
    response = client.get(address)
    assert response.status_code == 200, response.content
    return response.json()


def one(client: APIClient, product: Product) -> dict:
    return get(client, f"{PRODUCTS}{product.pk}/")


@pytest.fixture
def cuts_built(visitor: APIClient, snacks: Category) -> None:
    probe = add(snacks, "Generated probe product")
    found = get(visitor, PRODUCTS)[0]
    if "cut_price" not in found:
        pytest.skip("FR-12, price cuts, is not built yet")
    probe.delete()


@pytest.mark.usefixtures("cuts_built")
def test_a_cut_inside_its_dates_shows_the_cut_price_and_its_percentage_off(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    cut(
        puffs,
        Decimal("750.00"),
        starts=today() - timedelta(days=1),
        ends=today() + timedelta(days=1),
    )

    product = one(visitor, puffs)

    assert Decimal(product["price"]) == Decimal("1000.00")
    assert Decimal(product["cut_price"]) == Decimal("750.00")
    assert product["percent_off"] == 25
    listed = get(visitor, PRODUCTS)[0]
    assert Decimal(listed["cut_price"]) == Decimal("750.00")
    assert listed["percent_off"] == 25


@pytest.mark.usefixtures("cuts_built")
@pytest.mark.parametrize(
    "offset_starts,offset_ends",
    [(1, 5), (-5, -1)],
    ids=["still to come", "already past"],
)
def test_a_cut_outside_its_dates_shows_the_normal_price_only(
    visitor: APIClient, snacks: Category, offset_starts: int, offset_ends: int
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    cut(
        puffs,
        Decimal("750.00"),
        starts=today() + timedelta(days=offset_starts),
        ends=today() + timedelta(days=offset_ends),
    )

    product = one(visitor, puffs)

    assert Decimal(product["price"]) == Decimal("1000.00")
    assert product["cut_price"] is None
    assert product["percent_off"] is None


@pytest.mark.usefixtures("cuts_built")
@pytest.mark.parametrize("edge", ["starts", "ends"], ids=["first day", "last day"])
def test_a_cuts_first_and_last_day_are_both_included(
    visitor: APIClient, snacks: Category, edge: str
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    cut(
        puffs,
        Decimal("750.00"),
        starts=today() if edge == "starts" else today() - timedelta(days=3),
        ends=today() if edge == "ends" else today() + timedelta(days=3),
    )

    product = one(visitor, puffs)

    assert Decimal(product["cut_price"]) == Decimal("750.00")


@pytest.mark.usefixtures("cuts_built")
def test_a_product_with_no_cut_shows_no_cut_price_or_percentage(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))

    product = one(visitor, puffs)

    assert Decimal(product["price"]) == Decimal("1000.00")
    assert product["cut_price"] is None
    assert product["percent_off"] is None


@pytest.mark.usefixtures("cuts_built")
@pytest.mark.parametrize(
    "price,cut_price",
    [(Decimal("999.00"), Decimal("666.00")), (Decimal("300.00"), Decimal("1.00"))],
)
def test_the_percentage_off_is_rounded_to_the_nearest_whole_number(
    visitor: APIClient, snacks: Category, price: Decimal, cut_price: Decimal
) -> None:
    puffs = add(snacks, "Cheese puffs", price=price)
    cut(puffs, cut_price, starts=today(), ends=today())

    product = one(visitor, puffs)

    expected = round((price - cut_price) / price * 100)
    assert product["percent_off"] == expected
    assert isinstance(product["percent_off"], int)


@pytest.mark.usefixtures("cuts_built")
def test_a_cut_changes_the_shelf_price_only_never_the_old_price_itself(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    cut(puffs, Decimal("750.00"), starts=today(), ends=today())

    one(visitor, puffs)

    puffs.refresh_from_db()
    assert puffs.price == Decimal("1000.00")


@pytest.mark.usefixtures("cuts_built")
@pytest.mark.parametrize(
    "cut_price",
    [Decimal("0.00"), Decimal("-1.00"), Decimal("1000.00"), Decimal("1000.01")],
    ids=["zero", "negative", "equal to the old price", "more than the old price"],
)
def test_a_cut_price_must_be_more_than_zero_and_less_than_the_old_price(
    snacks: Category, cut_price: Decimal
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    puffs.cut_price = cut_price
    puffs.cut_starts = today()
    puffs.cut_ends = today()

    with pytest.raises(ValidationError):
        puffs.full_clean()


@pytest.mark.usefixtures("cuts_built")
def test_a_cut_needs_a_price_and_both_dates_together_or_none_of_them(snacks: Category) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))
    puffs.cut_price = Decimal("750.00")
    puffs.cut_starts = today()
    # cut_ends left unset.

    with pytest.raises(ValidationError):
        puffs.full_clean()


@pytest.mark.usefixtures("cuts_built")
def test_a_visitor_cannot_set_a_cut_through_the_products_address(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("1000.00"))

    for method in ("post", "put", "patch"):
        response = getattr(visitor, method)(
            f"{PRODUCTS}{puffs.pk}/",
            {"cut_price": "1.00", "cut_starts": str(today()), "cut_ends": str(today())},
            format="json",
        )
        assert response.status_code in (401, 403, 404, 405), (method, response.content)

    puffs.refresh_from_db()
    assert puffs.cut_price is None
