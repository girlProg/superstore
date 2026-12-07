"""Attempts to break the shelf as a visitor reads it.

Intent: FR-02 in board/features.yaml. Search matches part of a name, ignoring
capitals; out-of-stock products come last; the stock count is never shown; photos
are sent as small copies; anyone may read and nobody on a shop screen writes.
"""

import unicodedata
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db

CATEGORIES = "/api/v1/categories/"
PRODUCTS = "/api/v1/products/"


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


def found(client: APIClient, **query: str) -> list[str]:
    response = client.get(PRODUCTS, query)
    assert response.status_code == 200, response.content
    return [product["name"] for product in response.json()]


# Each of these means something else to a database's pattern match.
@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("%", ["100% juice"]),
        ("_", ["Snack_pack"]),
        ("\\", ["Salt \\ pepper"]),
        ("0% j", ["100% juice"]),
        ("k_p", ["Snack_pack"]),
        ("' OR 1=1 --", []),
        (".*", []),
    ],
)
def test_search_takes_what_is_typed_as_plain_text(
    visitor: APIClient, snacks: Category, typed: str, expected: list[str]
) -> None:
    for name in ("100% juice", "Snack_pack", "Salt \\ pepper", "Chin chin"):
        add(snacks, name)

    assert found(visitor, search=typed) == expected


@pytest.mark.parametrize(
    ("name", "typed"),
    [
        ("Ẹ̀wà flour", "ẹ̀WÀ"),
        ("Ọkà mix", "ọKÀ"),
        ("Crème biscuits", "CRÈME"),
    ],
)
def test_search_ignores_capitals_in_accented_names(
    visitor: APIClient, snacks: Category, name: str, typed: str
) -> None:
    add(snacks, unicodedata.normalize("NFC", name))
    add(snacks, "Chin chin")

    assert found(visitor, search=unicodedata.normalize("NFC", typed)) == [
        unicodedata.normalize("NFC", name)
    ]


# A phone keyboard adds a space after a word it suggests.
def test_search_ignores_spaces_typed_around_the_words(visitor: APIClient, snacks: Category) -> None:
    add(snacks, "Cheese puffs")
    add(snacks, "Chin chin")

    assert found(visitor, search="  puffs ") == ["Cheese puffs"]


def test_search_puts_out_of_stock_products_after_every_stocked_one(
    visitor: APIClient, snacks: Category
) -> None:
    drinks = Category.objects.create(name="Drinks")
    # The finished ones sort first by name, so only their stock level can move them.
    add(drinks, "Apple mix", stock_level=0)
    add(snacks, "Banana mix", stock_level=0)
    add(drinks, "Yam mix", stock_level=1)
    add(snacks, "Zobo mix", stock_level=2147483647)

    assert found(visitor, search="mix") == ["Yam mix", "Zobo mix", "Apple mix", "Banana mix"]


def test_a_search_and_a_category_together_narrow_both_ways(
    visitor: APIClient, snacks: Category
) -> None:
    drinks = Category.objects.create(name="Drinks")
    add(snacks, "Plantain chips")
    add(drinks, "Plantain drink")
    add(snacks, "Chin chin")

    assert found(visitor, category=str(snacks.pk), search="plantain") == ["Plantain chips"]


@pytest.mark.parametrize(
    "query",
    [
        {"category": "snacks"},
        {"category": "1 OR 1=1"},
        {"search": "chin\x00chin"},
    ],
    ids=["a name for an id", "injected id", "a null character"],
)
def test_a_query_that_makes_no_sense_is_refused_not_answered_with_the_shelf(
    visitor: APIClient, snacks: Category, query: dict[str, str]
) -> None:
    add(snacks, "Chin chin")

    response = visitor.get(PRODUCTS, query)

    assert response.status_code == 400, response.content
    assert "Chin chin" not in response.text


def test_a_category_that_is_not_there_has_no_products(visitor: APIClient, snacks: Category) -> None:
    add(snacks, "Chin chin")

    assert found(visitor, category="00000000-0000-7000-8000-000000000000") == []


@pytest.mark.parametrize(
    "address",
    [
        f"{PRODUCTS}00000000-0000-7000-8000-000000000000/",
        f"{PRODUCTS}chin-chin/",
        f"{PRODUCTS}1/",
    ],
)
def test_a_product_that_is_not_there_is_not_found(
    visitor: APIClient, snacks: Category, address: str
) -> None:
    add(snacks, "Chin chin")

    assert visitor.get(address).status_code == 404


@pytest.mark.parametrize("asked_with", ["stock_level", "ordering", "fields"])
def test_no_query_brings_out_the_stock_count(
    visitor: APIClient, snacks: Category, asked_with: str
) -> None:
    add(snacks, "Chin chin", stock_level=8317)

    response = visitor.get(PRODUCTS, {asked_with: "stock_level"})

    assert response.status_code == 200
    assert "8317" not in response.text
    assert "stock_level" not in response.text


@pytest.mark.parametrize("accept", ["application/json", "text/html"])
def test_the_page_a_browser_gets_from_the_api_hides_the_stock_count_too(
    visitor: APIClient, snacks: Category, accept: str
) -> None:
    puffs = add(snacks, "Chin chin", stock_level=8317)

    for address in (PRODUCTS, f"{PRODUCTS}{puffs.pk}/", CATEGORIES):
        response = visitor.get(address, headers={"Accept": accept})
        assert response.status_code == 200
        assert "8317" not in response.text


def a_picture(mode: str, file_format: str, **options: object) -> bytes:
    content = BytesIO()
    Image.new(mode, (2000, 1500)).save(content, format=file_format, **options)
    return content.getvalue()


# Every kind of file a phone, a scanner or a design tool hands to staff.
PHOTOS = {
    "print colours": ("photo.jpg", a_picture("CMYK", "JPEG")),
    "grey": ("photo.jpg", a_picture("L", "JPEG")),
    "black and white": ("photo.png", a_picture("1", "PNG")),
    "a palette with a clear colour": ("photo.png", a_picture("P", "PNG", transparency=0)),
    "grey with a clear layer": ("photo.png", a_picture("LA", "PNG")),
    "sixteen bits": ("photo.png", a_picture("I;16", "PNG")),
    "an old moving picture": ("photo.gif", a_picture("P", "GIF")),
    "a scan": ("photo.tiff", a_picture("RGB", "TIFF")),
}


@pytest.mark.parametrize(("filename", "content"), PHOTOS.values(), ids=PHOTOS.keys())
def test_every_kind_of_picture_is_sent_as_a_small_copy_a_browser_can_draw(
    visitor: APIClient, snacks: Category, media_root: Path, filename: str, content: bytes
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=SimpleUploadedFile(filename, content))

    address = visitor.get(f"{PRODUCTS}{puffs.pk}/").json()["photo"]

    assert address is not None
    with Image.open(media_root / address.removeprefix("/media/")) as copy:
        assert copy.format == "WEBP"
        assert copy.size == (1080, 810)


def test_a_card_gets_a_smaller_copy_than_the_product_page(
    visitor: APIClient, snacks: Category, media_root: Path
) -> None:
    puffs = add(
        snacks,
        "Cheese puffs",
        photo=SimpleUploadedFile("puffs.png", a_picture("RGB", "PNG")),
    )

    on_page = visitor.get(f"{PRODUCTS}{puffs.pk}/").json()["photo"]
    on_card = visitor.get(PRODUCTS).json()[0]["photo"]

    with (
        Image.open(media_root / on_card.removeprefix("/media/")) as card,
        Image.open(media_root / on_page.removeprefix("/media/")) as page,
    ):
        assert max(card.size) < max(page.size)


def test_a_new_photo_replaces_the_old_small_copy(
    visitor: APIClient, snacks: Category, media_root: Path
) -> None:
    def photo(colour: str) -> SimpleUploadedFile:
        content = BytesIO()
        Image.new("RGB", (900, 900), colour).save(content, format="PNG")
        return SimpleUploadedFile("puffs.png", content.getvalue())

    puffs = add(snacks, "Cheese puffs", photo=photo("red"))
    address = f"{PRODUCTS}{puffs.pk}/"
    first = visitor.get(address).json()["photo"]

    puffs.photo = photo("blue")
    puffs.save()
    second = visitor.get(address).json()["photo"]

    assert second != first
    with Image.open(media_root / second.removeprefix("/media/")) as copy:
        red, _green, blue = copy.convert("RGB").getpixel((0, 0))
        assert blue > 200 > 50 > red


def test_one_damaged_photo_does_not_take_the_shelf_down(
    visitor: APIClient, snacks: Category
) -> None:
    add(snacks, "Cheese puffs", photo=SimpleUploadedFile("puffs.png", b"not a picture"))
    add(snacks, "Chin chin", photo=SimpleUploadedFile("chin.png", a_picture("RGB", "PNG")))

    listed = visitor.get(PRODUCTS)

    assert listed.status_code == 200
    photos = {item["name"]: item["photo"] for item in listed.json()}
    assert photos["Cheese puffs"] is None
    assert photos["Chin chin"].startswith("/media/")
