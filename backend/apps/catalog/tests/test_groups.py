"""FR-18: groups inside a category, as the shelf's API shows them."""

import pytest
from rest_framework.test import APIClient

from apps.catalog.tests.factories import CategoryFactory, GroupFactory, ProductFactory

pytestmark = pytest.mark.django_db


def test_groups_list_every_group_with_its_category() -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    GroupFactory.create(name="Eggs", category=dairy)
    GroupFactory.create(name="Cheese", category=dairy)

    response = APIClient().get("/api/v1/groups/")

    assert response.status_code == 200, response.content
    body = response.json()
    assert {group["name"] for group in body} == {"Eggs", "Cheese"}
    assert next(group for group in body if group["name"] == "Eggs")["category"] == str(dairy.pk)


def test_a_products_group_shows_on_the_shelf() -> None:
    eggs = GroupFactory.create(name="Eggs")
    product = ProductFactory.create(category=eggs.category, group=eggs)

    response = APIClient().get(f"/api/v1/products/{product.pk}/")

    assert response.json()["group"] == str(eggs.pk)


def test_a_product_with_no_group_shows_none() -> None:
    product = ProductFactory.create()

    response = APIClient().get(f"/api/v1/products/{product.pk}/")

    assert response.json()["group"] is None
