"""FR-18's dashboard section: staff add, change and remove a category's groups,
in the same style as Banners.
"""

from typing import TYPE_CHECKING

import pytest
from django.urls import Resolver404, resolve
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory
from apps.catalog.tests.factories import CategoryFactory, GroupFactory, ProductFactory

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


NOTHING = "00000000-0000-7000-8000-000000000000"

# A group's own address exists once staff can change groups through the API.
pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        not is_routed(f"/api/v1/categories/{NOTHING}/groups/{NOTHING}/"),
        reason="FR-18, changing groups in the dashboard, is not built yet",
    ),
]


def groups_address(category_pk: object) -> str:
    return f"/api/v1/categories/{category_pk}/groups/"


def group_address(category_pk: object, group_pk: object) -> str:
    return f"/api/v1/categories/{category_pk}/groups/{group_pk}/"


@pytest.fixture(autouse=True)
def media_root(settings: "Settings", tmp_path: "Path") -> "Path":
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


def test_staff_add_a_group_to_a_category(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")

    response = staff.post(groups_address(dairy.pk), {"name": "Cheese"}, format="json")

    assert response.status_code == 201, response.content
    assert response.json()["name"] == "Cheese"


def test_a_group_needs_a_name(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")

    response = staff.post(groups_address(dairy.pk), {"name": ""}, format="json")

    assert response.status_code == 400, response.content


def test_a_second_group_with_the_same_name_in_the_category_is_refused(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    GroupFactory.create(name="Cheese", category=dairy)

    response = staff.post(groups_address(dairy.pk), {"name": "CHEESE"}, format="json")

    assert response.status_code == 400, response.content
    assert "name" in response.json()


def test_the_same_group_name_may_be_added_to_a_different_category(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    snacks = CategoryFactory.create(name="Snacks")
    GroupFactory.create(name="Favourites", category=dairy)

    response = staff.post(groups_address(snacks.pk), {"name": "Favourites"}, format="json")

    assert response.status_code == 201, response.content


def test_staff_change_a_groups_name(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    cheese = GroupFactory.create(name="Cheese", category=dairy)

    response = staff.patch(group_address(dairy.pk, cheese.pk), {"name": "Cheeses"}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["name"] == "Cheeses"


def test_changing_a_groups_name_to_its_own_current_name_is_not_a_clash(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    cheese = GroupFactory.create(name="Cheese", category=dairy)

    response = staff.patch(group_address(dairy.pk, cheese.pk), {"name": "Cheese"}, format="json")

    assert response.status_code == 200, response.content


def test_staff_remove_a_group(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    cheese = GroupFactory.create(name="Cheese", category=dairy)

    response = staff.delete(group_address(dairy.pk, cheese.pk))

    assert response.status_code == 204, response.content
    assert staff.get(groups_address(dairy.pk)).json() == []


def test_deleting_a_group_a_product_uses_is_refused_with_a_clean_400(staff: APIClient) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    cheese = GroupFactory.create(name="Cheese", category=dairy)
    ProductFactory.create(category=dairy, group=cheese)

    response = staff.delete(group_address(dairy.pk, cheese.pk))

    assert response.status_code == 400, response.content


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_write_groups_through_the_api(visitor: APIClient, method: str) -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    group = GroupFactory.create(name="Cheese", category=dairy)
    address = groups_address(dairy.pk) if method == "post" else group_address(dairy.pk, group.pk)

    response = getattr(visitor, method)(address, {"name": "Changed"}, format="json")

    assert response.status_code in (401, 403, 404, 405), response.content
    group.refresh_from_db()
    assert group.name == "Cheese"
