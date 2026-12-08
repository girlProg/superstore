"""Browser tests for ticket FR-13, round category pictures in staff order, in
board/features.yaml.

The home screen's row of category links (`nav[aria-label="Categories"]`, from
test_step1_screens_browser.py and reference picture 01) shows each category's picture as a
round image, named after the category, when it has one, and shows categories in the order
staff set through `position`, as test_fr13_category_pictures.py describes.

The row only lists categories with a product on the shelf, as it already does; each test
here gives its categories one, so this ticket's own behaviour is what is being checked.

These tests are skipped until a category answers with a "photo" key.
"""

import re
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from playwright.sync_api import Locator, Page, expect
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

CATEGORIES = "/api/v1/categories/"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture(autouse=True)
def pictures_built(db: None) -> None:  # noqa: ARG001
    probe = Category.objects.create(name="Generated probe category")
    found = APIClient().get(CATEGORIES).json()[0]
    probe.delete()
    if "photo" not in found:
        pytest.skip("FR-13, round category pictures in staff order, is not built yet")


def picture(width: int, height: int, name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (width, height), "orange").save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def add_category(name: str, **changed: object) -> Category:
    category = Category.objects.create(name=name, **changed)
    Product.objects.create(
        name=f"Generated product in {name}",
        category=category,
        size="Big",
        price=Decimal("700.00"),
        stock_level=12,
    )
    return category


def categories_row(page: Page) -> Locator:
    return page.get_by_role("navigation", name="Categories")


def loaded_width(image: Locator) -> int:
    expect(image).to_be_visible()
    image.evaluate("element => element.decode()")
    return image.evaluate("element => element.naturalWidth")


def test_a_category_with_a_picture_shows_it_round_in_the_categories_row(page: Page) -> None:
    add_category("Snacks", photo=picture(1200, 1200, "snacks.png"))

    page.goto("/")

    link = categories_row(page).get_by_role("link", name=re.compile("Snacks"))
    image = link.get_by_role("img")
    assert loaded_width(image) > 0
    assert image.evaluate("element => getComputedStyle(element).borderRadius") not in ("", "0px")


def test_a_category_with_no_picture_shows_its_name_only(page: Page) -> None:
    add_category("Snacks")

    page.goto("/")

    link = categories_row(page).get_by_role("link", name=re.compile("Snacks"))
    expect(link).to_be_visible()
    expect(link.get_by_role("img")).to_have_count(0)


def test_categories_show_in_the_order_staff_set(page: Page) -> None:
    add_category("Snacks", position=2)
    add_category("Dairy and eggs", position=1)
    add_category("Drinks", position=3)

    page.goto("/")

    expect(categories_row(page).get_by_role("link")).to_have_text(
        [re.compile("Dairy and eggs"), re.compile("Snacks"), re.compile("Drinks")]
    )
