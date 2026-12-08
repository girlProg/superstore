"""Browser tests for ticket FR-12, price cuts, in board/features.yaml.

A product's cut is set on the Product model, as test_fr12_price_cuts.py describes
(`cut_price`, `cut_starts`, `cut_ends`), through the admin, since no dashboard screen
is given for it.

When a product's cut is active, its card (on the home screen and its category screen)
and its product page show:
- the cut price,
- the old price in text with a struck-through look (CSS `text-decoration-line:
  line-through`, as reference pictures 02 and 03 draw it),
- a badge of text containing "%" and the rounded percentage off.

Outside its dates, or with no cut at all, a product shows its price exactly as
FR-02's tests already check: one price, with no struck-through text and no "%" badge.

These tests are skipped until a product answers with a "cut_price" key.
"""

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.utils import timezone
from playwright.sync_api import Locator, Page, expect
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

PRODUCTS = "/api/v1/products/"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture(autouse=True)
def cuts_built(db: None) -> None:  # noqa: ARG001
    probe = Product.objects.create(
        name="Generated probe product",
        category=Category.objects.create(name="Generated probe category"),
        size="",
        price=Decimal("1.00"),
        stock_level=1,
    )
    found = APIClient().get(PRODUCTS).json()[0]
    probe.delete()
    probe.category.delete()
    if "cut_price" not in found:
        pytest.skip("FR-12, price cuts, is not built yet")


def today() -> date:
    return timezone.localdate()


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def cut(product: Product, price: Decimal, *, starts: date, ends: date) -> Product:
    product.cut_price = price
    product.cut_starts = starts
    product.cut_ends = ends
    product.save()
    return product


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def open_category(page: Page, name: str) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(name))).first.tap()


def line_through(locator: Locator) -> bool:
    # text-decoration-line is not an inherited CSS property, so an ancestor can draw the
    # line through a piece of text whose own computed style still reads "none"; walk up
    # to the element that actually carries the style.
    return locator.first.evaluate(
        """element => {
            for (let node = element; node; node = node.parentElement) {
                if (getComputedStyle(node).textDecorationLine.includes('line-through')) {
                    return true;
                }
            }
            return false;
        }"""
    )


def test_a_product_with_an_active_cut_shows_the_cut_price_old_price_struck_through_and_a_badge(
    page: Page,
) -> None:
    # Kept under 1,000: FR-02's price shows thousands grouped with a comma.
    puffs = add("Snacks", "Cheese puffs", price=Decimal("800.00"))
    cut(
        puffs,
        Decimal("600.00"),
        starts=today() - timedelta(days=1),
        ends=today() + timedelta(days=1),
    )

    open_category(page, "Snacks")

    tile = card(page, "Cheese puffs")
    expect(tile).to_contain_text("600")
    expect(tile).to_contain_text("800")
    expect(tile).to_contain_text(re.compile(r"25\s*%"))
    assert line_through(tile.get_by_text("800", exact=False))

    tile.tap()

    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    body = page.locator("body")
    expect(body).to_contain_text("600")
    expect(body).to_contain_text(re.compile(r"25\s*%"))
    assert line_through(page.get_by_text("800", exact=False))


def test_a_product_with_no_active_cut_shows_its_price_plainly(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("800.00"))

    open_category(page, "Snacks")

    tile = card(page, "Cheese puffs")
    expect(tile).to_contain_text("800")
    expect(tile).not_to_contain_text("%")
    assert not line_through(tile.get_by_text("800", exact=False))


def test_a_cut_outside_its_dates_shows_the_normal_price_only(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs", price=Decimal("800.00"))
    cut(
        puffs,
        Decimal("600.00"),
        starts=today() + timedelta(days=2),
        ends=today() + timedelta(days=5),
    )

    open_category(page, "Snacks")

    tile = card(page, "Cheese puffs")
    expect(tile).to_contain_text("800")
    expect(tile).not_to_contain_text("600")
    expect(tile).not_to_contain_text("%")
