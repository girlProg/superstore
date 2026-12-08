"""Acceptance tests for ticket FR-13, round category pictures in staff order, in
board/features.yaml.

The build adds two fields to Category: `photo` (an image, blank) and `position` (a whole
number, staff's own order, lowest shown first; ties broken by name, the same tie-break
FR-01 already gives categories with no order of their own).

GET /api/v1/categories/ gains a "photo" key on each category (a media address, sent as a
small copy the way a product's photo already is, or null with no picture) and answers the
categories ordered by `position` then name, instead of by name alone.

These tests are skipped until a category answers with a "photo" key.
"""

from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import Category

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

CATEGORIES = "/api/v1/categories/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


def picture(width: int, height: int, name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.effect_noise((width, height), 64).convert("RGB").save(content, format="JPEG", quality=95)
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/jpeg")


def get(client: APIClient, address: str) -> list[dict]:
    response = client.get(address)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.fixture
def pictures_built(visitor: APIClient) -> None:
    probe = Category.objects.create(name="Generated probe category")
    found = get(visitor, CATEGORIES)[0]
    probe.delete()
    if "photo" not in found:
        pytest.skip("FR-13, round category pictures in staff order, is not built yet")


@pytest.mark.usefixtures("pictures_built")
def test_a_category_with_a_picture_shows_it_as_a_small_copy(
    visitor: APIClient, media_root: Path
) -> None:
    Category.objects.create(name="Snacks", photo=picture(3000, 2000, "snacks.jpg"))

    found = get(visitor, CATEGORIES)[0]

    address = unquote(urlsplit(found["photo"]).path)
    assert address.startswith("/media/")
    copy = media_root / address.removeprefix("/media/")
    with Image.open(copy) as small:
        # Three device pixels for each of the 360 a phone screen is wide.
        assert max(small.size) <= 1080


@pytest.mark.usefixtures("pictures_built")
def test_a_category_with_no_picture_shows_its_name_only(visitor: APIClient) -> None:
    Category.objects.create(name="Snacks")

    found = get(visitor, CATEGORIES)[0]

    assert found == {
        "id": str(Category.objects.get().pk),
        "name": "Snacks",
        "photo": None,
        "position": 0,
    }


@pytest.mark.usefixtures("pictures_built")
def test_the_categories_show_in_the_order_staff_set(visitor: APIClient) -> None:
    Category.objects.create(name="Snacks", position=2)
    Category.objects.create(name="Dairy and eggs", position=1)
    Category.objects.create(name="Drinks", position=3)

    found = get(visitor, CATEGORIES)

    assert [category["name"] for category in found] == ["Dairy and eggs", "Snacks", "Drinks"]


@pytest.mark.usefixtures("pictures_built")
def test_categories_tied_on_position_fall_back_to_name_order(visitor: APIClient) -> None:
    Category.objects.create(name="Snacks", position=1)
    Category.objects.create(name="Dairy and eggs", position=1)

    found = get(visitor, CATEGORIES)

    assert [category["name"] for category in found] == ["Dairy and eggs", "Snacks"]


@pytest.mark.usefixtures("pictures_built")
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_change_a_categorys_picture_or_order(
    visitor: APIClient, method: str
) -> None:
    category = Category.objects.create(name="Snacks", position=1)

    response = getattr(visitor, method)(
        CATEGORIES, {"name": "Changed", "position": 9}, format="json"
    )

    assert response.status_code in (401, 403, 404, 405), response.content
    category.refresh_from_db()
    assert (category.name, category.position) == ("Snacks", 1)
