"""Acceptance tests for ticket FR-18, groups inside a category, in board/features.yaml.

The build adds a Group: id, name, category (a required foreign key to Category, protected
from deletion while a product uses it). A product gains an optional group, a foreign key
to Group that must belong to the product's own category.

- GET /api/v1/categories/<category id>/groups/ answers [{"id", "name"}], open to anyone,
  in name order (the ticket does not say an order for groups, unlike FR-13's categories,
  so these tests expect the same alphabetical order Category itself already uses).
- GET /api/v1/products/, narrowed by ?category=, gains a "group" key on each product: the
  group's id, or null for a product in no group. A product's group is never read from
  another category's groups.

A group's name is unique within its own category (ignoring capitals), the same rule FR-01
sets for a category's name; the same name may be used in two different categories. Deleting
a category deletes its groups (cascade), the same rule as elsewhere in the shelf, but
deleting a group a product uses is refused, the same rule FR-01 sets for categories.

These tests are skipped until Product.catalog gains a Group model. They import it only
once that is true, since a model that does not exist yet cannot be imported.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

import apps.catalog.models as catalog_models
import pytest
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if not hasattr(catalog_models, "Group"):
    pytest.skip("FR-18, groups inside a category, is not built yet", allow_module_level=True)

Group = catalog_models.Group

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

PRODUCTS = "/api/v1/products/"

pytestmark = pytest.mark.django_db


def groups_address(category: Category) -> str:
    return f"/api/v1/categories/{category.pk}/groups/"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


@pytest.fixture
def dairy() -> Category:
    return Category.objects.create(name="Dairy and eggs")


def add(category: Category, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(name=name, category=category, **values)


def get(client: APIClient, address: str, **query: str) -> object:
    response = client.get(address, query)
    assert response.status_code == 200, response.content
    return response.json()


def test_a_categorys_groups_list_in_name_order(visitor: APIClient, dairy: Category) -> None:
    Group.objects.create(name="Cheese", category=dairy)
    Group.objects.create(name="Eggs", category=dairy)

    found = get(visitor, groups_address(dairy))

    assert [group["name"] for group in found] == ["Cheese", "Eggs"]
    assert all(set(group) == {"id", "name"} for group in found)


def test_a_category_with_no_groups_lists_none(visitor: APIClient, dairy: Category) -> None:
    assert get(visitor, groups_address(dairy)) == []


def test_only_the_categorys_own_groups_are_listed(visitor: APIClient, dairy: Category) -> None:
    snacks = Category.objects.create(name="Snacks")
    Group.objects.create(name="Chips", category=snacks)
    Group.objects.create(name="Eggs", category=dairy)

    found = get(visitor, groups_address(dairy))

    assert [group["name"] for group in found] == ["Eggs"]


def test_a_product_in_a_group_carries_that_groups_id(visitor: APIClient, dairy: Category) -> None:
    eggs = Group.objects.create(name="Eggs", category=dairy)
    add(dairy, "Egg carton", group=eggs)
    add(dairy, "Evaporated milk")

    found = {product["name"]: product for product in get(visitor, PRODUCTS, category=str(dairy.pk))}

    assert found["Egg carton"]["group"] == str(eggs.pk)
    assert found["Evaporated milk"]["group"] is None


def test_a_product_in_a_category_but_no_group_still_shows_in_that_category(
    visitor: APIClient, dairy: Category
) -> None:
    eggs = Group.objects.create(name="Eggs", category=dairy)
    add(dairy, "Egg carton", group=eggs)
    add(dairy, "Evaporated milk")

    names = {product["name"] for product in get(visitor, PRODUCTS, category=str(dairy.pk))}

    assert names == {"Egg carton", "Evaporated milk"}


def test_two_groups_in_one_category_cannot_share_a_name_in_any_capitals(dairy: Category) -> None:
    Group.objects.create(name="Eggs", category=dairy)

    with pytest.raises(ValidationError):
        Group(name="EGGS", category=dairy).full_clean()


def test_the_same_group_name_may_be_used_in_two_different_categories(dairy: Category) -> None:
    snacks = Category.objects.create(name="Snacks")
    Group.objects.create(name="Favourites", category=dairy)

    Group(name="Favourites", category=snacks).full_clean()  # does not raise


def test_a_products_group_must_belong_to_the_products_own_category(dairy: Category) -> None:
    snacks = Category.objects.create(name="Snacks")
    chips = Group.objects.create(name="Chips", category=snacks)
    carton = add(dairy, "Egg carton")
    carton.group = chips

    with pytest.raises(ValidationError):
        carton.full_clean()


def test_a_group_a_product_uses_cannot_be_deleted(dairy: Category) -> None:
    eggs = Group.objects.create(name="Eggs", category=dairy)
    add(dairy, "Egg carton", group=eggs)

    with pytest.raises(ProtectedError):
        eggs.delete()


def test_deleting_a_category_deletes_its_groups(dairy: Category) -> None:
    Group.objects.create(name="Eggs", category=dairy)
    dairy.delete()

    assert Group.objects.count() == 0


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_write_groups_through_the_api(
    visitor: APIClient, dairy: Category, method: str
) -> None:
    eggs = Group.objects.create(name="Eggs", category=dairy)

    response = getattr(visitor, method)(groups_address(dairy), {"name": "Changed"}, format="json")

    assert response.status_code in (401, 403, 404, 405), response.content
    eggs.refresh_from_db()
    assert eggs.name == "Eggs"
