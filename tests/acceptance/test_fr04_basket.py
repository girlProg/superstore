"""Acceptance tests for ticket FR-04, basket, in board/features.yaml.

The basket is kept on the customer's phone. The phone holds, for each item, the product,
its quantity and its missing-item choice; the server holds no basket and gives the prices.
The build provides one address for that, open to anyone, which saves nothing:

- POST /api/v1/basket/ with
  {"items": [{"product": <product id>, "quantity": <whole number, at least 1>,
              "missing_item_choice": "swap" | "refund" | "ask"}]}
  answers 200 with
  {"items": [{"product", "name", "size", "photo", "price", "quantity",
              "missing_item_choice"}],
   "subtotal": <decimal>}
  with one item for each item sent. "price" is the product's price on the shelf and
  "photo" a media address or null, as the products address gives them. Anything else
  the phone sends, such as a price or a subtotal, is ignored. A quantity or a choice
  outside these values is refused with 400.

The choices are, in the shop's words: "swap" is Swap for something similar, the default;
"refund" is Leave it out and refund me; "ask" is Ask me first.

These tests are skipped until the build adds that address.
"""

from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

BASKET = "/api/v1/basket/"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not is_routed(BASKET), reason="FR-04, basket, is not built yet"),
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


def item(product: Product, quantity: int = 1, choice: str = "swap", **extra: object) -> dict:
    return {
        "product": str(product.pk),
        "quantity": quantity,
        "missing_item_choice": choice,
    } | extra


def ask(client: APIClient, items: list[dict], **extra: object) -> dict:
    response = client.post(BASKET, {"items": items} | extra, format="json")
    assert response.status_code == 200, response.content
    return response.json()


def by_product(basket: dict) -> dict[str, dict]:
    return {line["product"]: line for line in basket["items"]}


def every_value(data: object) -> list[object]:
    if isinstance(data, dict):
        return [value for item in data.values() for value in every_value(item)]
    if isinstance(data, list):
        return [value for item in data for value in every_value(item)]
    return [data]


def row_counts() -> dict[str, int]:
    return {model._meta.label: model._default_manager.count() for model in apps.get_models()}


def test_a_basket_keeps_the_quantity_and_missing_item_choice_of_each_item(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs")
    chin_chin = add(snacks, "Chin chin")
    milk = add(snacks, "Evaporated milk", size="160 g")

    basket = ask(
        visitor,
        [item(puffs, 2, "swap"), item(chin_chin, 1, "refund"), item(milk, 5, "ask")],
    )

    lines = by_product(basket)
    assert len(basket["items"]) == 3
    kept = {
        name: (lines[str(product.pk)]["quantity"], lines[str(product.pk)]["missing_item_choice"])
        for name, product in (("puffs", puffs), ("chin chin", chin_chin), ("milk", milk))
    }
    assert kept == {"puffs": (2, "swap"), "chin chin": (1, "refund"), "milk": (5, "ask")}


def test_the_subtotal_totals_the_prices_from_the_shelf(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    chin_chin = add(snacks, "Chin chin", price=Decimal("200.00"))
    milk = add(snacks, "Evaporated milk", price=Decimal("99.99"))

    basket = ask(visitor, [item(puffs, 2), item(chin_chin, 1), item(milk, 3)])

    lines = by_product(basket)
    assert Decimal(lines[str(puffs.pk)]["price"]) == Decimal("150.50")
    assert Decimal(lines[str(chin_chin.pk)]["price"]) == Decimal("200.00")
    assert Decimal(lines[str(milk.pk)]["price"]) == Decimal("99.99")
    # 2 x 150.50 + 1 x 200.00 + 3 x 99.99
    assert Decimal(basket["subtotal"]) == Decimal("800.97")


def test_an_empty_basket_has_a_subtotal_of_nothing(visitor: APIClient) -> None:
    basket = ask(visitor, [])

    assert basket["items"] == []
    assert Decimal(basket["subtotal"]) == 0


def test_prices_and_subtotal_never_come_from_what_the_phone_sends(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))

    basket = ask(
        visitor,
        [item(puffs, 2, price="1.00", subtotal="2.00", name="Changed")],
        subtotal="2.00",
    )

    line = by_product(basket)[str(puffs.pk)]
    assert (line["name"], Decimal(line["price"])) == ("Cheese puffs", Decimal("700.00"))
    assert Decimal(basket["subtotal"]) == Decimal("1400.00")


def test_a_price_changed_on_the_shelf_changes_the_basket(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))
    held = [item(puffs, 3)]
    assert Decimal(ask(visitor, held)["subtotal"]) == Decimal("2100.00")

    puffs.price = Decimal("750.00")
    puffs.save()

    basket = ask(visitor, held)

    assert Decimal(by_product(basket)[str(puffs.pk)]["price"]) == Decimal("750.00")
    assert Decimal(basket["subtotal"]) == Decimal("2250.00")


def test_each_item_carries_what_the_basket_screen_shows(
    visitor: APIClient, snacks: Category
) -> None:
    content = BytesIO()
    Image.new("RGB", (1200, 1200), "orange").save(content, format="JPEG")
    puffs = add(
        snacks,
        "Cheese puffs",
        price=Decimal("700.50"),
        photo=SimpleUploadedFile("puffs.jpg", content.getvalue(), content_type="image/jpeg"),
    )
    chin_chin = add(snacks, "Chin chin", size="")

    lines = by_product(ask(visitor, [item(puffs), item(chin_chin)]))

    with_photo = lines[str(puffs.pk)]
    assert (with_photo["name"], with_photo["size"], Decimal(with_photo["price"])) == (
        "Cheese puffs",
        "Big",
        Decimal("700.50"),
    )
    assert unquote(urlsplit(with_photo["photo"]).path).startswith("/media/")
    without_photo = lines[str(chin_chin.pk)]
    assert (without_photo["name"], without_photo["size"], without_photo["photo"]) == (
        "Chin chin",
        "",
        None,
    )


@pytest.mark.parametrize("choice", ["", "cancel", "Swap for something similar", None, 1])
def test_only_the_three_missing_item_choices_are_kept(
    visitor: APIClient, snacks: Category, choice: object
) -> None:
    puffs = add(snacks, "Cheese puffs")

    response = visitor.post(BASKET, {"items": [item(puffs, 1, choice)]}, format="json")

    assert response.status_code == 400, response.content


@pytest.mark.parametrize("quantity", [0, -1, 1.5, "two", None])
def test_a_quantity_is_a_whole_number_of_at_least_one(
    visitor: APIClient, snacks: Category, quantity: object
) -> None:
    puffs = add(snacks, "Cheese puffs")

    response = visitor.post(BASKET, {"items": [item(puffs, quantity)]}, format="json")

    assert response.status_code == 400, response.content


def test_the_server_keeps_no_basket_and_changes_no_product(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"), stock_level=12)
    before = row_counts()

    ask(visitor, [item(puffs, 4, "ask", price="1.00")])

    assert row_counts() == before
    puffs.refresh_from_db()
    assert (puffs.price, puffs.stock_level) == (Decimal("700.00"), 12)


def test_the_stock_count_is_never_sent(visitor: APIClient, snacks: Category) -> None:
    puffs = add(snacks, "Cheese puffs", stock_level=8317)

    basket = ask(visitor, [item(puffs)])

    assert "Cheese puffs" in every_value(basket)
    assert not {8317, "8317"} & set(every_value(basket))
    assert "stock_level" not in basket["items"][0]
