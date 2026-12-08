"""How staff keep the shelf, as the FR-01 notes in board/features.yaml describe."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from PIL import Image
from pytest_django import Settings

from apps.accounts.tests.factories import UserFactory
from apps.catalog.models import Category, Product
from apps.catalog.tests.factories import CategoryFactory, ProductFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client(client: Client) -> Client:
    client.force_login(UserFactory.create(is_superuser=True))
    return client


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def a_photo() -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (8, 8), "orange").save(content, "PNG")
    return SimpleUploadedFile("cheese-puffs.png", content.getvalue(), content_type="image/png")


def listed(client: Client, **query: str) -> set[str]:
    response = client.get(reverse("admin:catalog_product_changelist"), query)
    return {product.name for product in response.context["cl"].result_list}


def test_staff_add_a_product_with_a_photo(staff_client: Client, media_root: Path) -> None:
    snacks = CategoryFactory.create(name="Snacks")

    response = staff_client.post(
        reverse("admin:catalog_product_add"),
        {
            "name": "Cheese puffs",
            "size": "Big",
            "price": "700",
            "photo": a_photo(),
            "category": str(snacks.id),
            "stock_level": "12",
        },
    )

    assert response.status_code == 302
    product = Product.objects.get()
    assert (product.name, product.size, product.category) == ("Cheese puffs", "Big", snacks)
    assert (product.price, product.stock_level) == (Decimal("700.00"), 12)
    assert product.photo.name == "products/cheese-puffs.png"
    assert (media_root / "products" / "cheese-puffs.png").is_file()


def test_a_photo_that_is_not_an_image_is_refused(staff_client: Client) -> None:
    response = staff_client.post(
        reverse("admin:catalog_product_add"),
        {
            "name": "Cheese puffs",
            "price": "700",
            "photo": SimpleUploadedFile("photo.png", b"not an image", content_type="image/png"),
            "category": str(CategoryFactory.create().id),
            "stock_level": "1",
        },
    )

    assert response.status_code == 200
    assert "photo" in response.context["adminform"].form.errors
    assert not Product.objects.exists()


def test_price_and_stock_level_changed_in_the_list_are_read_back(staff_client: Client) -> None:
    product = ProductFactory.create(price=Decimal("700.00"), stock_level=12)
    list_url = reverse("admin:catalog_product_changelist")

    response = staff_client.post(
        list_url,
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(product.id),
            "form-0-price": "750",
            "form-0-stock_level": "0",
            "_save": "Save",
        },
    )

    assert response.status_code == 302
    in_list = staff_client.get(list_url).context["cl"].formset.forms[0]
    on_page = (
        staff_client.get(reverse("admin:catalog_product_change", args=[product.id]))
        .context["adminform"]
        .form
    )
    for form in (in_list, on_page):
        assert (form["price"].value(), form["stock_level"].value()) == (Decimal("750.00"), 0)


def test_the_list_shows_what_the_notes_name(staff_client: Client) -> None:
    ProductFactory.create(
        name="Cheese puffs", size="Big", category=CategoryFactory.create(name="Snacks")
    )

    response = staff_client.get(reverse("admin:catalog_product_changelist"))

    for column in ("name", "size", "category", "price", "stock_level"):
        assert f"column-{column}" in response.text
    assert "Cheese puffs" in response.text
    assert "Snacks" in response.text


def test_staff_search_the_list_by_name(staff_client: Client) -> None:
    ProductFactory.create(name="Cheese puffs")
    ProductFactory.create(name="Table salt")

    assert listed(staff_client, q="puff") == {"Cheese puffs"}


def test_staff_filter_the_list_by_category(staff_client: Client) -> None:
    ProductFactory.create(name="Cheese puffs", category=CategoryFactory.create(name="Snacks"))
    ProductFactory.create(name="Table salt")
    list_url = reverse("admin:catalog_product_changelist")

    # Follow the choice the page offers: Django accepts a hand-typed category
    # query even when the list has no category filter.
    changelist = staff_client.get(list_url).context["cl"]
    offered = {
        choice["display"]: choice["query_string"]
        for spec in changelist.filter_specs
        for choice in spec.choices(changelist)
    }
    response = staff_client.get(list_url + offered["Snacks"])

    assert [product.name for product in response.context["cl"].result_list] == ["Cheese puffs"]


@pytest.mark.parametrize(
    ("choice", "names"),
    [("none", {"Table salt"}), ("some", {"Cheese puffs"})],
)
def test_staff_filter_the_list_by_stock_level(
    staff_client: Client, choice: str, names: set[str]
) -> None:
    ProductFactory.create(name="Cheese puffs", stock_level=3)
    ProductFactory.create(name="Table salt", stock_level=0)

    assert listed(staff_client, stock_level=choice) == names


# FR-13: staff set the order categories show in, from the admin's category list.


def test_a_categorys_order_changed_in_the_list_is_read_back(staff_client: Client) -> None:
    category = CategoryFactory.create(position=1)
    list_url = reverse("admin:catalog_category_changelist")

    response = staff_client.post(
        list_url,
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(category.id),
            "form-0-position": "5",
            "_save": "Save",
        },
    )

    assert response.status_code == 302
    category.refresh_from_db()
    assert category.position == 5


def test_staff_add_a_category_with_a_photo(staff_client: Client, media_root: Path) -> None:
    response = staff_client.post(
        reverse("admin:catalog_category_add"),
        {"name": "Dairy and eggs", "photo": a_photo(), "position": "1"},
    )

    assert response.status_code == 302
    category = Category.objects.get()
    assert category.photo.name == "categories/cheese-puffs.png"
    assert (media_root / "categories" / "cheese-puffs.png").is_file()
