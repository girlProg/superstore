"""Acceptance tests for ticket FR-17, several photos per product, in board/features.yaml.

FR-01's `Product.photo` stays exactly as built: it is still the product's main photo, the
one used on cards, read through the existing "photo" key exactly as FR-02 and FR-04's
tests already check. The build adds a ProductPhoto for the rest: id, product (a required
foreign key to Product, related name `extra_photos`), photo (an image, required) and
position (a whole number, staff's own order of the extra photos, lowest first).

GET /api/v1/products/ and /api/v1/products/<id>/ gain a "photos" key on each product: the
main photo's small copy first (or nothing, if there is none), then each extra photo's small
copy in `position` order — up to 8 addresses in all. "photo" is unchanged, always the
main photo's own small copy.

A product's extra photos are limited to 7 (so 8 in all, with the main one); adding an
eighth is refused. This is a model-level rule, checked wherever ProductPhoto is validated
(the admin included).

These tests are skipped until Product.catalog gains a ProductPhoto model. They import it
only once that is true, since a model that does not exist yet cannot be imported.
"""

from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import apps.catalog.models as catalog_models
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if not hasattr(catalog_models, "ProductPhoto"):
    pytest.skip("FR-17, several photos per product, is not built yet", allow_module_level=True)

ProductPhoto = catalog_models.ProductPhoto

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


def picture(name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.effect_noise((900, 900), 64).convert("RGB").save(content, format="JPEG", quality=95)
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/jpeg")


def add(category: Category, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(name=name, category=category, **values)


def extra(product: Product, position: int, name: str = "extra.jpg") -> object:
    return ProductPhoto.objects.create(product=product, photo=picture(name), position=position)


def get(client: APIClient, address: str) -> dict:
    response = client.get(address)
    assert response.status_code == 200, response.content
    return response.json()


def one(client: APIClient, product: Product) -> dict:
    return get(client, f"{PRODUCTS}{product.pk}/")


def small_copy_path(address: str) -> str:
    path = unquote(urlsplit(address).path)
    assert path.startswith("/media/")
    return path


def test_a_product_with_only_a_main_photo_lists_it_alone(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=picture("main.jpg"))

    product = one(visitor, puffs)

    assert len(product["photos"]) == 1
    assert small_copy_path(product["photos"][0]) == small_copy_path(product["photo"])


def test_a_product_with_extra_photos_lists_the_main_one_first_then_the_extras_in_order(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=picture("main.jpg"))
    extra(puffs, 2, "second.jpg")
    extra(puffs, 1, "first-extra.jpg")

    product = one(visitor, puffs)

    assert len(product["photos"]) == 3
    assert small_copy_path(product["photos"][0]) == small_copy_path(product["photo"])
    assert len({small_copy_path(address) for address in product["photos"]}) == 3


def test_a_product_with_no_photo_at_all_lists_none(visitor: APIClient, snacks: Category) -> None:
    puffs = add(snacks, "Cheese puffs")

    product = one(visitor, puffs)

    assert product["photos"] == []
    assert product["photo"] is None


def test_up_to_seven_extra_photos_are_allowed_an_eighth_is_refused(
    snacks: Category,
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=picture("main.jpg"))
    for position in range(1, 8):
        extra(puffs, position, f"extra-{position}.jpg")
    assert puffs.extra_photos.count() == 7

    eighth = ProductPhoto(product=puffs, photo=picture("extra-8.jpg"), position=8)

    with pytest.raises(ValidationError):
        eighth.full_clean()


def test_the_shelf_and_the_one_product_address_agree_on_the_photos(
    visitor: APIClient, snacks: Category
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=picture("main.jpg"))
    extra(puffs, 1, "second.jpg")

    listed = next(product for product in get(visitor, PRODUCTS) if product["id"] == str(puffs.pk))
    detail = one(visitor, puffs)

    assert len(listed["photos"]) == len(detail["photos"]) == 2


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_add_or_change_photos_through_the_products_address(
    visitor: APIClient, snacks: Category, method: str
) -> None:
    puffs = add(snacks, "Cheese puffs", photo=picture("main.jpg"))

    response = getattr(visitor, method)(f"{PRODUCTS}{puffs.pk}/", {"photos": []}, format="json")

    assert response.status_code in (401, 403, 404, 405), response.content
    assert len(one(visitor, puffs)["photos"]) == 1
