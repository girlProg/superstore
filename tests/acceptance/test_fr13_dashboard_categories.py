"""FR-13's dashboard section: staff add, change and remove a category, setting its
round picture and the order categories show in, in the same style as Banners.
"""

from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from django.urls import Resolver404, resolve
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory
from apps.catalog.tests.factories import CategoryFactory

if TYPE_CHECKING:
    from pytest_django import Settings

CATEGORIES = "/api/v1/categories/"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


# A category's own address exists once staff can change categories through the API.
pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        not is_routed(f"{CATEGORIES}00000000-0000-7000-8000-000000000000/"),
        reason="FR-13, changing categories in the dashboard, is not built yet",
    ),
]


@pytest.fixture(autouse=True)
def media_root(settings: "Settings", tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(SuperuserFactory.create())
    return client


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


def picture(name: str = "category.jpg") -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (400, 400), "green").save(content, format="JPEG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/jpeg")


def test_staff_add_a_category_with_a_picture_and_a_position(staff: APIClient) -> None:
    response = staff.post(
        CATEGORIES,
        {"name": "Dairy and eggs", "photo": picture(), "position": 2},
        format="multipart",
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["name"] == "Dairy and eggs"
    assert body["position"] == 2
    assert body["photo"] is not None


def test_a_category_can_be_added_with_no_picture(staff: APIClient) -> None:
    response = staff.post(CATEGORIES, {"name": "Snacks"}, format="multipart")

    assert response.status_code == 201, response.content
    assert response.json()["photo"] is None


def test_a_category_needs_a_name(staff: APIClient) -> None:
    response = staff.post(CATEGORIES, {"name": ""}, format="multipart")

    assert response.status_code == 400, response.content


def test_a_second_category_with_the_same_name_is_refused(staff: APIClient) -> None:
    CategoryFactory.create(name="Snacks")

    response = staff.post(CATEGORIES, {"name": "snacks"}, format="multipart")

    assert response.status_code == 400, response.content
    assert "name" in response.json()


def test_staff_change_a_categorys_name_picture_and_position(staff: APIClient) -> None:
    category = CategoryFactory.create(name="Snacks", position=0)

    response = staff.patch(
        f"{CATEGORIES}{category.pk}/",
        {"name": "Snacks and crisps", "photo": picture(), "position": 5},
        format="multipart",
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["name"] == "Snacks and crisps"
    assert body["position"] == 5
    assert body["photo"] is not None


def test_changing_a_categorys_name_to_its_own_current_name_is_not_a_clash(
    staff: APIClient,
) -> None:
    category = CategoryFactory.create(name="Snacks")

    response = staff.patch(f"{CATEGORIES}{category.pk}/", {"name": "Snacks"}, format="multipart")

    assert response.status_code == 200, response.content


def test_staff_remove_a_category(staff: APIClient) -> None:
    category = CategoryFactory.create(name="Snacks")

    response = staff.delete(f"{CATEGORIES}{category.pk}/")

    assert response.status_code == 204, response.content
    assert staff.get(CATEGORIES).json() == []


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_write_categories_through_the_api(visitor: APIClient, method: str) -> None:
    category = CategoryFactory.create(name="Snacks")
    address = CATEGORIES if method == "post" else f"{CATEGORIES}{category.pk}/"

    response = getattr(visitor, method)(address, {"name": "Changed"}, format="json")

    assert response.status_code in (401, 403, 404, 405), response.content
    assert visitor.get(CATEGORIES).json()[0]["name"] == "Snacks"
