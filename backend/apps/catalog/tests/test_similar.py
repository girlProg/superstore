"""FR-15: the similar products a product page shows."""

import uuid

import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory
from apps.catalog.models import Product
from apps.catalog.tests.factories import CategoryFactory, ProductFactory

pytestmark = pytest.mark.django_db


def similar(product: Product) -> list[str]:
    response = APIClient().get(f"/api/v1/products/{product.pk}/similar/")
    assert response.status_code == 200, response.content
    return [each["name"] for each in response.json()]


def set_similar_products(count: int) -> int:
    staff = APIClient()
    staff.force_login(SuperuserFactory.create())
    response = staff.patch("/api/v1/store/", {"similar_products": count}, format="json")
    return response.status_code


def test_other_products_from_the_category_with_out_of_stock_last() -> None:
    category = CategoryFactory.create()
    opened = ProductFactory.create(name="Bread", category=category, stock_level=4)
    ProductFactory.create(name="Apples", category=category, stock_level=0)
    ProductFactory.create(name="Butter", category=category, stock_level=2)
    ProductFactory.create(name="Cheese", category=category, stock_level=9)
    ProductFactory.create(name="Rice", stock_level=5)

    assert similar(opened) == ["Butter", "Cheese", "Apples"]


def test_eight_show_until_staff_change_it() -> None:
    category = CategoryFactory.create()
    opened, *_ = ProductFactory.create_batch(12, category=category, stock_level=1)

    assert len(similar(opened)) == 8
    assert set_similar_products(3) == 200
    assert len(similar(opened)) == 3


@pytest.mark.parametrize("count", [0, -1, 51, "eight"])
def test_a_count_outside_one_to_fifty_is_refused(count: object) -> None:
    assert set_similar_products(count) == 400  # type: ignore[arg-type]
    assert APIClient().get("/api/v1/store/").json()["similar_products"] == 8


def test_a_product_alone_in_its_category_has_none() -> None:
    assert similar(ProductFactory.create()) == []


def test_a_missing_product_is_not_found() -> None:
    response = APIClient().get(f"/api/v1/products/{uuid.uuid7()}/similar/")

    assert response.status_code == 404
