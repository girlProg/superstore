"""Browser tests for ticket FR-18, groups inside a category, in board/features.yaml.

A category's screen (opened as test_step1_screens_browser.py describes) gains, for each
of the category's groups, a heading naming the group and a row of that group's product
cards that scrolls sideways, as reference picture 03 draws for "Eggs" and "Cheese" inside
"Dairy and eggs". A product in the category but in no group still shows on the screen.

A category with no groups keeps the flat list FR-02 already tests; these tests use a
category that has groups.

These tests are skipped until Product.catalog gains a Group model, as
test_fr18_category_groups.py describes, which they import only once that is true.
"""

import re
from decimal import Decimal
from typing import TYPE_CHECKING

import apps.catalog.models as catalog_models
import pytest
from playwright.sync_api import Locator, Page, expect

from apps.catalog.models import Category, Product

if not hasattr(catalog_models, "Group"):
    pytest.skip("FR-18, groups inside a category, is not built yet", allow_module_level=True)

Group = catalog_models.Group

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def add(category: Category, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(name=name, category=category, **values)


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def open_category(page: Page, name: str) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(name))).first.tap()


def assert_fits_the_phone(page: Page) -> None:
    # window.innerWidth grows with a too-wide page on a phone, so it cannot be the limit.
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def test_a_category_with_two_groups_shows_each_groups_products_in_its_own_row(
    page: Page,
) -> None:
    dairy = Category.objects.create(name="Dairy and eggs")
    eggs = Group.objects.create(name="Eggs", category=dairy)
    cheese = Group.objects.create(name="Cheese", category=dairy)
    add(dairy, "Egg carton", group=eggs)
    add(dairy, "Quail eggs", group=eggs)
    add(dairy, "Cheddar", group=cheese)

    open_category(page, "Dairy and eggs")

    # exact=True: "Eggs" is otherwise a substring match of the "Dairy and eggs" heading too.
    expect(page.get_by_role("heading", name="Eggs", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Cheese", exact=True)).to_be_visible()
    assert_fits_the_phone(page)

    card(page, "Egg carton").tap()
    expect(page.get_by_role("heading", name="Egg carton")).to_be_visible()


def test_a_product_in_the_category_but_in_no_group_still_shows_on_the_screen(
    page: Page,
) -> None:
    dairy = Category.objects.create(name="Dairy and eggs")
    eggs = Group.objects.create(name="Eggs", category=dairy)
    add(dairy, "Egg carton", group=eggs)
    add(dairy, "Evaporated milk")

    open_category(page, "Dairy and eggs")

    expect(card(page, "Egg carton")).to_be_visible()
    expect(card(page, "Evaporated milk")).to_be_visible()


def test_each_groups_row_scrolls_sideways_and_the_page_does_not(page: Page) -> None:
    dairy = Category.objects.create(name="Dairy and eggs")
    eggs = Group.objects.create(name="Eggs", category=dairy)
    names = [f"Generated egg {number}" for number in range(1, 9)]
    for name in names:
        add(dairy, name, group=eggs)

    open_category(page, "Dairy and eggs")

    row = page.get_by_role("link").filter(has_text=re.compile("|".join(map(re.escape, names))))
    expect(row).to_have_count(8)
    tops = {round(box["y"]) for box in (link.bounding_box() for link in row.all()) if box}
    assert len(tops) == 1, "the group's row sits on one line"
    first, last = row.first, row.last
    expect(first).to_be_in_viewport()
    expect(last).not_to_be_in_viewport()
    assert_fits_the_phone(page)

    first.hover()
    page.mouse.wheel(4000, 0)

    expect(last).to_be_in_viewport()
    assert page.evaluate("window.scrollX") == 0
    assert_fits_the_phone(page)
