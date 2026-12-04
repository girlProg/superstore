"""Acceptance tests for ticket FR-01, the shelf, in board/features.yaml."""

from html.parser import HTMLParser
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.accounts.models import User
from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from django.test import Client
    from pytest_django import Settings

pytestmark = pytest.mark.django_db


class ProductPage(HTMLParser):
    """What the product's admin page shows: filled fields, chosen options and links."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.values: dict[str, str] = {}
        self.links: list[str] = []
        self._select = ""
        self._chosen = False
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "input":
            self.values[attributes.get("name", "")] = attributes.get("value", "")
        elif tag == "select":
            self._select = attributes["name"]
        elif tag == "option":
            self._chosen = "selected" in attributes
        elif tag == "a":
            self.links.append(attributes.get("href", ""))

    def handle_data(self, data: str) -> None:
        if self._chosen and data.strip():
            self.values[self._select] = data.strip()

    def handle_endtag(self, tag: str) -> None:
        if tag == "option":
            self._chosen = False


class ProductList(HTMLParser):
    """The rows of the admin list, as column name to what the cell shows.

    An editable cell shows the value of its input, any other cell its text.
    """

    def __init__(self, html: str) -> None:
        super().__init__()
        self.rows: list[dict[str, str]] = []
        self._in_body = False
        self._column = ""
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "tbody":
            self._in_body = True
        elif self._in_body and tag == "tr":
            self.rows.append({})
        elif self._in_body and tag in ("td", "th"):
            classes = attributes.get("class", "").split()
            self._column = next(
                (name.removeprefix("field-") for name in classes if name.startswith("field-")), ""
            )
        elif self._column and tag == "input" and attributes.get("type") != "hidden":
            self.rows[-1][self._column] = attributes.get("value", "")

    def handle_data(self, data: str) -> None:
        if self._column and data.strip():
            self.rows[-1][self._column] = data.strip()

    def handle_endtag(self, tag: str) -> None:
        if tag == "tbody":
            self._in_body = False
        elif tag in ("td", "th"):
            self._column = ""


def photo_of_cheese_puffs() -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (40, 40), "orange").save(content, format="JPEG")
    return SimpleUploadedFile("cheese-puffs.jpg", content.getvalue(), content_type="image/jpeg")


def test_a_superuser_adds_a_product_and_changes_its_price_and_stock_level(
    client: Client, settings: Settings, tmp_path: Path
) -> None:
    settings.MEDIA_ROOT = tmp_path
    client.force_login(
        User.objects.create_superuser(
            "store.manager@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    snacks = Category.objects.create(name="Snacks")

    added = client.post(
        reverse("admin:catalog_product_add"),
        {
            "name": "Cheese puffs",
            "size": "Big",
            "price": "700",
            "photo": photo_of_cheese_puffs(),
            "category": str(snacks.pk),
            "stock_level": "24",
        },
    )
    assert added.status_code == 302, added.content.decode()
    product_id = Product.objects.get().pk
    list_url = reverse("admin:catalog_product_changelist")

    changed = client.post(
        list_url,
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(product_id),
            "form-0-price": "750",
            "form-0-stock_level": "0",
            "_save": "Save",
        },
    )
    assert changed.status_code == 302, changed.content.decode()

    page = ProductPage(
        client.get(reverse("admin:catalog_product_change", args=[product_id])).content.decode()
    )
    fields = ("name", "size", "price", "category", "stock_level")
    assert {field: page.values.get(field) for field in fields} == {
        "name": "Cheese puffs",
        "size": "Big",
        "price": "750.00",
        "category": "Snacks",
        "stock_level": "0",
    }
    assert any(link.startswith("/media/products/") for link in page.links), page.links

    listing = ProductList(client.get(list_url).content.decode())
    assert [{field: row.get(field) for field in fields} for row in listing.rows] == [
        {
            "name": "Cheese puffs",
            "size": "Big",
            "price": "750.00",
            "category": "Snacks",
            "stock_level": "0",
        }
    ]


@pytest.mark.parametrize("page", ["admin:catalog_product_changelist", "admin:catalog_product_add"])
def test_a_user_who_is_not_a_superuser_is_sent_to_sign_in(client: Client, page: str) -> None:
    client.force_login(
        User.objects.create_user(
            "customer@example.test", "Generated Customer", "a-generated-passphrase-91"
        )
    )

    response = client.get(reverse(page))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("admin:login"))
