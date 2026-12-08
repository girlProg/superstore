"""Browser tests for ticket FR-17, several photos per product, in board/features.yaml.

The product page's photo is a `role="tablist"` labelled "Product photos", under reference
picture 04's row of dots: one `role="tab"` for each of the product's photos, labelled
"Photo <n> of <count>". The selected tab (`aria-selected="true"`) is the one shown large,
named after the product as FR-02's tests already check; tapping a dot selects it, and the
customer may also swipe the photo itself to move to the next or previous one. A product
with only its main photo has no tablist at all, the same single photo FR-02 already tests.

Only the main (first) photo ever shows on a card, exactly as FR-02 already tests.

Photos are seeded through ProductPhoto, as test_fr17_product_photos.py describes.

These tests are skipped until Product.catalog gains a ProductPhoto model, which they
import only once that is true.
"""

import re
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING

import apps.catalog.models as catalog_models
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from playwright.sync_api import Locator, Page, expect

from apps.catalog.models import Category, Product

if not hasattr(catalog_models, "ProductPhoto"):
    pytest.skip("FR-17, several photos per product, is not built yet", allow_module_level=True)

ProductPhoto = catalog_models.ProductPhoto

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def picture(colour: str, name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (900, 900), colour).save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def extra(product: Product, position: int, colour: str) -> None:
    ProductPhoto.objects.create(
        product=product, photo=picture(colour, f"{colour}.png"), position=position
    )


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def open_category(page: Page, name: str) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(name))).first.tap()


def main_photo(page: Page, name: str) -> Locator:
    return page.get_by_role("img", name=re.compile(re.escape(name)))


def loaded_width(image: Locator) -> int:
    expect(image).to_be_visible()
    image.evaluate("element => element.decode()")
    return image.evaluate("element => element.naturalWidth")


def photo_tabs(page: Page) -> Locator:
    return page.get_by_role("tablist", name="Product photos").get_by_role("tab")


def test_a_product_with_three_photos_shows_three_dots_and_only_the_first_on_its_card(
    page: Page,
) -> None:
    puffs = add("Snacks", "Cheese puffs", photo=picture("orange", "main.png"))
    extra(puffs, 1, "green")
    extra(puffs, 2, "blue")

    open_category(page, "Snacks")

    tile = card(page, "Cheese puffs")
    assert loaded_width(tile.locator("img")) > 0
    expect(tile.locator("img")).to_have_count(1)

    tile.tap()

    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    assert loaded_width(main_photo(page, "Cheese puffs")) > 0
    expect(photo_tabs(page)).to_have_count(3)
    expect(photo_tabs(page).first).to_have_attribute("aria-selected", "true")


def test_tapping_a_dot_selects_that_photo(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs", photo=picture("orange", "main.png"))
    extra(puffs, 1, "green")
    extra(puffs, 2, "blue")

    open_category(page, "Snacks")
    card(page, "Cheese puffs").tap()

    photo_tabs(page).nth(2).tap()

    expect(photo_tabs(page).nth(2)).to_have_attribute("aria-selected", "true")
    expect(photo_tabs(page).first).to_have_attribute("aria-selected", "false")
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()


def test_a_customer_swipes_to_the_next_photo(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs", photo=picture("orange", "main.png"))
    extra(puffs, 1, "green")

    open_category(page, "Snacks")
    card(page, "Cheese puffs").tap()
    photo = main_photo(page, "Cheese puffs")
    box = photo.bounding_box()
    assert box is not None

    page.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.2, box["y"] + box["height"] / 2, steps=10)
    page.mouse.up()

    expect(photo_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")


def test_a_product_with_only_its_main_photo_has_no_dots(page: Page) -> None:
    add("Snacks", "Cheese puffs", photo=picture("orange", "main.png"))

    open_category(page, "Snacks")
    card(page, "Cheese puffs").tap()

    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    expect(page.get_by_role("tablist", name="Product photos")).to_have_count(0)
