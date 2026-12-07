"""Acceptance tests for ticket FR-02, browse and search, in board/features.yaml.

The build provides three read-only addresses, open to anyone, each list unpaged:

- GET /api/v1/categories/ answers [{"id", "name"}]
- GET /api/v1/products/, narrowed by ?category=<category id> and ?search=<text>,
  answers [{"id", "name", "size", "price", "photo", "category", "out_of_stock"}],
  in the order the shop shows them. "category" is the category's id and "photo"
  is a media address or null.
- GET /api/v1/products/<id>/ answers one product in the same shape.

These tests are skipped until the build adds the category or product address.
"""

from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

CATEGORIES = "/api/v1/categories/"
PRODUCTS = "/api/v1/products/"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        not (is_routed(CATEGORIES) or is_routed(PRODUCTS)),
        reason="FR-02, browse and search, is not built yet",
    ),
]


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


def get(client: APIClient, address: str, **query: str) -> object:
    response = client.get(address, query)
    assert response.status_code == 200, response.content
    return response.json()


def names(products: list[dict]) -> list[str]:
    return [product["name"] for product in products]


def every_value(data: object) -> list[object]:
    if isinstance(data, dict):
        return [value for item in data.values() for value in every_value(item)]
    if isinstance(data, list):
        return [value for item in data for value in every_value(item)]
    return [data]


def test_a_visitor_finds_a_product_by_browsing_its_category(
    visitor: APIClient, snacks: Category
) -> None:
    dairy = Category.objects.create(name="Dairy and eggs")
    add(snacks, "Cheese puffs", price=Decimal("700.50"))
    add(dairy, "Evaporated milk", size="160 g")

    categories = {category["name"]: category["id"] for category in get(visitor, CATEGORIES)}
    found = get(visitor, PRODUCTS, category=categories["Snacks"])

    assert set(categories) == {"Snacks", "Dairy and eggs"}
    assert names(found) == ["Cheese puffs"]
    product = found[0]
    assert (product["size"], Decimal(product["price"]), product["category"]) == (
        "Big",
        Decimal("700.50"),
        str(snacks.pk),
    )
    assert product["out_of_stock"] is False
    assert product["photo"] is None


@pytest.mark.parametrize("typed", ["puff", "PUFF", "se pu"])
def test_a_visitor_finds_a_product_by_part_of_its_name_ignoring_capitals(
    visitor: APIClient, snacks: Category, typed: str
) -> None:
    add(snacks, "Cheese puffs")
    add(snacks, "Chin chin")

    assert names(get(visitor, PRODUCTS, search=typed)) == ["Cheese puffs"]


@pytest.mark.parametrize("typed", ["Snacks", "Big"], ids=["category name", "size"])
def test_search_looks_at_the_name_only(visitor: APIClient, snacks: Category, typed: str) -> None:
    add(snacks, "Cheese puffs", size="Big")

    assert get(visitor, PRODUCTS, search=typed) == []


def test_a_visitor_reads_one_product(visitor: APIClient, snacks: Category) -> None:
    puffs = add(snacks, "Cheese puffs")
    add(snacks, "Chin chin")

    product = get(visitor, f"{PRODUCTS}{puffs.pk}/")

    assert (product["id"], product["name"], product["size"]) == (
        str(puffs.pk),
        "Cheese puffs",
        "Big",
    )


def test_out_of_stock_products_are_marked_and_come_last_in_their_category(
    visitor: APIClient, snacks: Category
) -> None:
    # The finished ones sort first by name, so only their stock level can move them.
    add(snacks, "Almonds", stock_level=0)
    add(snacks, "Banana chips", stock_level=3)
    add(snacks, "Cheese puffs", stock_level=0)
    add(snacks, "Chin chin", stock_level=1)

    found = get(visitor, PRODUCTS, category=str(snacks.pk))

    marks = [(product["name"], product["out_of_stock"]) for product in found]
    assert sorted(marks[:2]) == [("Banana chips", False), ("Chin chin", False)]
    assert sorted(marks[2:]) == [("Almonds", True), ("Cheese puffs", True)]


@pytest.mark.parametrize("address", ["list", "search", "category", "one"])
def test_the_stock_count_is_never_sent(visitor: APIClient, snacks: Category, address: str) -> None:
    puffs = add(snacks, "Cheese puffs", stock_level=8317)
    reads = {
        "list": (PRODUCTS, {}),
        "search": (PRODUCTS, {"search": "puffs"}),
        "category": (PRODUCTS, {"category": str(snacks.pk)}),
        "one": (f"{PRODUCTS}{puffs.pk}/", {}),
    }
    where, query = reads[address]

    data = get(visitor, where, **query)

    assert "Cheese puffs" in every_value(data)
    assert not {8317, "8317"} & set(every_value(data))
    for product in data if isinstance(data, list) else [data]:
        assert "stock_level" not in product


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_change_the_shelf(
    visitor: APIClient, snacks: Category, method: str
) -> None:
    puffs = add(snacks, "Cheese puffs")
    change = {"name": "Changed", "price": "1", "category": str(snacks.pk), "stock_level": 0}

    for address in (PRODUCTS, f"{PRODUCTS}{puffs.pk}/", CATEGORIES):
        response = getattr(visitor, method)(address, change, format="json")
        assert response.status_code in (401, 403, 404, 405), (address, response.content)

    assert list(Product.objects.values_list("name", "price", "stock_level")) == [
        ("Cheese puffs", Decimal("700.00"), 12)
    ]
    assert list(Category.objects.values_list("name", flat=True)) == ["Snacks"]


def test_a_photo_is_sent_as_a_small_copy(
    visitor: APIClient, snacks: Category, media_root: Path
) -> None:
    original = BytesIO()
    Image.effect_noise((3000, 2000), 64).convert("RGB").save(original, format="JPEG", quality=95)
    puffs = add(
        snacks,
        "Cheese puffs",
        photo=SimpleUploadedFile("puffs.jpg", original.getvalue(), content_type="image/jpeg"),
    )

    sent = get(visitor, f"{PRODUCTS}{puffs.pk}/")["photo"]
    listed = get(visitor, PRODUCTS)[0]["photo"]

    for photo in (sent, listed):
        address = unquote(urlsplit(photo).path)
        assert address.startswith("/media/")
        copy = media_root / address.removeprefix("/media/")
        with Image.open(copy) as picture:
            # Three device pixels for each of the 360 a phone screen is wide.
            assert max(picture.size) <= 1080
        assert copy.stat().st_size < len(original.getvalue())
