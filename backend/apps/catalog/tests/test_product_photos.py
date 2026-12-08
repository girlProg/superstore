"""FR-17: a product may have more than one photo, the main one first."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.catalog.models import MAX_EXTRA_PHOTOS, Category, Product, ProductPhoto
from apps.catalog.tests.factories import CategoryFactory, ProductFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def photo(name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (100, 100), "orange").save(content, format="JPEG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/jpeg")


def product_with_photo() -> Product:
    return Product.objects.create(
        name="Cheese puffs",
        size="Big",
        price=Decimal("700.00"),
        category=Category.objects.create(name="Snacks"),
        photo=photo("main.jpg"),
    )


def test_the_product_page_lists_the_main_photo_first_then_the_extra_ones_in_order() -> None:
    puffs = product_with_photo()
    ProductPhoto.objects.create(product=puffs, photo=photo("second.jpg"), position=1)
    ProductPhoto.objects.create(product=puffs, photo=photo("first-extra.jpg"), position=0)

    body = APIClient().get(f"/api/v1/products/{puffs.pk}/").json()

    assert len(body["photos"]) == 3
    assert body["photos"][0] == body["photo"]
    assert body["photos"][0] != body["photos"][1] != body["photos"][2]


def test_a_product_with_only_a_main_photo_lists_just_that_one() -> None:
    puffs = product_with_photo()

    body = APIClient().get(f"/api/v1/products/{puffs.pk}/").json()

    assert body["photos"] == [body["photo"]]


def test_a_product_with_no_photo_at_all_lists_none() -> None:
    puffs = ProductFactory.create()

    body = APIClient().get(f"/api/v1/products/{puffs.pk}/").json()

    assert body["photo"] is None
    assert body["photos"] == []


def test_a_product_list_entry_shows_every_photo_too() -> None:
    puffs = product_with_photo()
    ProductPhoto.objects.create(product=puffs, photo=photo("second.jpg"), position=0)

    body = APIClient().get("/api/v1/products/").json()

    assert len(body[0]["photos"]) == 2


def test_a_product_may_have_at_most_seven_extra_photos() -> None:
    puffs = ProductFactory.create(category=CategoryFactory.create())
    for order in range(MAX_EXTRA_PHOTOS):
        ProductPhoto.objects.create(product=puffs, photo=photo(f"{order}.jpg"), position=order)
    one_too_many = ProductPhoto(product=puffs, photo=photo("extra.jpg"), position=MAX_EXTRA_PHOTOS)

    with pytest.raises(ValidationError, match="at most 7 extra photos"):
        one_too_many.full_clean()


def test_two_extra_photos_of_one_product_cannot_share_an_order() -> None:
    puffs = product_with_photo()
    ProductPhoto.objects.create(product=puffs, photo=photo("first.jpg"), position=0)

    with pytest.raises(ValidationError, match="cannot share an order"):
        ProductPhoto(product=puffs, photo=photo("second.jpg"), position=0).full_clean()


def test_staff_add_an_extra_photo_in_the_admin(media_root: Path) -> None:
    client = Client()
    client.force_login(UserFactory.create(is_superuser=True))
    puffs = product_with_photo()

    response = client.post(
        reverse("admin:catalog_productphoto_add"),
        {"product": str(puffs.id), "photo": photo("extra.jpg"), "position": "0"},
    )

    assert response.status_code == 302
    extra = ProductPhoto.objects.get()
    assert (extra.product_id, extra.position) == (puffs.id, 0)
    assert (media_root / "products" / "extra.jpg").is_file()
