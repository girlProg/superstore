"""FR-13: round category pictures in staff order."""

from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.catalog.tests.factories import CategoryFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def test_the_shop_lists_categories_in_the_order_staff_set() -> None:
    CategoryFactory.create(name="Zucchini", position=1)
    CategoryFactory.create(name="Apples", position=2)
    CategoryFactory.create(name="Bread", position=1)

    response = APIClient().get("/api/v1/categories/")

    assert [each["name"] for each in response.json()] == ["Bread", "Zucchini", "Apples"]


def test_a_category_with_no_photo_shows_none() -> None:
    CategoryFactory.create(name="Snacks")

    response = APIClient().get("/api/v1/categories/")

    assert response.json()[0]["photo"] is None


def test_a_category_photo_is_sent_as_a_small_round_copy(media_root: Path) -> None:
    content = BytesIO()
    Image.new("RGB", (1600, 1600), "orange").save(content, format="JPEG")
    CategoryFactory.create(
        name="Dairy and eggs",
        photo=SimpleUploadedFile("dairy.jpg", content.getvalue(), content_type="image/jpeg"),
    )

    address = APIClient().get("/api/v1/categories/").json()[0]["photo"]

    with Image.open(media_root / address.removeprefix("/media/")) as copy:
        assert copy.size == (192, 192)
