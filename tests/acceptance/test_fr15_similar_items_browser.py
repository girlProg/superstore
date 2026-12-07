"""Browser tests for ticket FR-15, similar items on the product page, in board/features.yaml.

The product page, from test_step1_screens_browser.py, gains a row under a heading that
says "Similar", as in reference picture 04. Each product in it is a card that is one
link, as on the home screen, holding the product's name and its out-of-stock mark.

How many show is set through /api/v1/store/, as test_fr15_similar_items.py describes,
and these tests are skipped until that address answers with the setting.
"""

import re
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.test import Client
from django.urls import reverse
from playwright.sync_api import Locator, Page, expect
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

STORE = "/api/v1/store/"
PASSPHRASE = "a-generated-passphrase-91"
STAFF_EMAIL = "store.manager@example.test"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def staff() -> APIClient:
    user = User.objects.filter(email=STAFF_EMAIL).first() or User.objects.create_superuser(
        STAFF_EMAIL, "Generated Manager", PASSPHRASE
    )
    client = APIClient()
    client.force_login(user)
    return client


def whole_numbers(data: object, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], int]:
    if isinstance(data, dict):
        return {
            found: number
            for key, value in data.items()
            for found, number in whole_numbers(value, (*path, key)).items()
        }
    # A bool is an int to Python, but not a number to the store.
    if isinstance(data, int) and not isinstance(data, bool):
        return {path: data}
    return {}


@pytest.fixture
def how_many() -> tuple[str, ...]:
    """Where in the store settings the setting for how many products show sits."""
    response = APIClient().get(STORE)
    assert response.status_code == 200, response.content
    numbers = whole_numbers(response.json())
    if not numbers:
        pytest.skip("FR-15, similar items on the product page, is not built yet")
    assert len(numbers) == 1, f"FR-10 has no whole-number setting, so FR-15 adds one: {numbers}"
    return next(iter(numbers))


def show(how_many: tuple[str, ...], count: int) -> None:
    change: object = count
    for key in reversed(how_many):
        change = {key: change}
    response = staff().patch(STORE, change, format="json")
    assert response.status_code == 200, response.content


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def cards(page: Page, names: list[str]) -> Locator:
    return page.get_by_role("link").filter(has_text=re.compile("|".join(map(re.escape, names))))


def open_product(page: Page, product: Product) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(product.category.name))).first.tap()
    card(page, product.name).tap()
    expect(page.get_by_role("heading", name=product.name)).to_be_visible()
    expect(page.get_by_role("heading", name=re.compile("similar", re.IGNORECASE))).to_be_visible()


def shown_in_order(page: Page, names: list[str], count: int) -> list[str]:
    row = cards(page, names)
    expect(row).to_have_count(count)
    return [next(name for name in names if name in text) for text in row.all_inner_texts()]


def assert_fits_the_phone(page: Page) -> None:
    # window.innerWidth grows with a too-wide page on a phone, so it cannot be the limit.
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


@pytest.mark.usefixtures("how_many")
def test_a_product_page_shows_other_products_from_its_own_category_but_never_itself(
    page: Page,
) -> None:
    puffs = add("Snacks", "Cheese puffs")
    add("Snacks", "Chin chin")
    add("Snacks", "Plantain chips")
    add("Dairy and eggs", "Evaporated milk")

    open_product(page, puffs)

    expect(card(page, "Chin chin")).to_be_visible()
    expect(card(page, "Plantain chips")).to_be_visible()
    expect(card(page, "Cheese puffs")).to_have_count(0)
    expect(card(page, "Evaporated milk")).to_have_count(0)
    assert_fits_the_phone(page)

    card(page, "Chin chin").tap()

    expect(page.get_by_role("heading", name="Chin chin")).to_be_visible()
    expect(card(page, "Cheese puffs")).to_be_visible()
    expect(card(page, "Plantain chips")).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)
    expect(card(page, "Evaporated milk")).to_have_count(0)


@pytest.mark.usefixtures("how_many")
def test_out_of_stock_products_come_last_in_the_row_and_are_marked(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs")
    # The finished ones sort first by name, so only their stock level can move them.
    finished = ["Almonds", "Cashews"]
    on_the_shelf = ["Banana chips", "Chin chin"]
    for name in finished:
        add("Snacks", name, stock_level=0)
    for name in on_the_shelf:
        add("Snacks", name, stock_level=1)

    open_product(page, puffs)

    order = shown_in_order(page, finished + on_the_shelf, 4)
    assert sorted(order[:2]) == on_the_shelf
    assert sorted(order[2:]) == finished
    for name in finished:
        expect(card(page, name)).to_contain_text("Out of stock")
    for name in on_the_shelf:
        expect(card(page, name)).not_to_contain_text("Out of stock")


@pytest.mark.usefixtures("how_many")
def test_the_row_shows_8_and_keeps_products_on_the_shelf_before_finished_ones(
    page: Page,
) -> None:
    puffs = add("Snacks", "Cheese puffs")
    finished = ["Almonds", "Apricots"]
    on_the_shelf = [
        "Banana chips",
        "Biscuits",
        "Chin chin",
        "Coconut flakes",
        "Peanuts",
        "Plantain chips",
        "Popcorn",
    ]
    for name in finished:
        add("Snacks", name, stock_level=0)
    for name in on_the_shelf:
        add("Snacks", name)
    add("Dairy and eggs", "Evaporated milk")

    open_product(page, puffs)

    order = shown_in_order(page, finished + on_the_shelf, 8)
    assert sorted(order[:7]) == on_the_shelf
    assert order[7] in finished
    expect(card(page, "Cheese puffs")).to_have_count(0)
    expect(card(page, "Evaporated milk")).to_have_count(0)


def test_the_row_shows_as_many_as_staff_set_and_never_more_than_there_are(
    page: Page, how_many: tuple[str, ...]
) -> None:
    puffs = add("Snacks", "Cheese puffs")
    others = ["Banana chips", "Chin chin", "Peanuts", "Plantain chips", "Popcorn"]
    for name in others:
        add("Snacks", name)

    show(how_many, 3)
    open_product(page, puffs)
    shown_in_order(page, others, 3)

    show(how_many, 20)
    page.reload()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    assert sorted(shown_in_order(page, others, 5)) == others
    expect(card(page, "Cheese puffs")).to_have_count(0)


@pytest.mark.usefixtures("how_many")
def test_a_product_staff_add_in_the_admin_joins_the_row_with_no_more_work(page: Page) -> None:
    staff()
    client = Client()
    client.force_login(User.objects.get(email=STAFF_EMAIL))
    puffs = add("Snacks", "Cheese puffs")
    dairy = Category.objects.create(name="Dairy and eggs")
    fields = {"name": "Chin chin", "size": "Big", "price": "700", "stock_level": "5"}

    added = client.post(
        reverse("admin:catalog_product_add"), fields | {"category": str(puffs.category.pk)}
    )
    assert added.status_code == 302, added.content.decode()

    open_product(page, puffs)
    expect(card(page, "Chin chin")).to_be_visible()

    chin_chin = Product.objects.get(name="Chin chin")
    moved = client.post(
        reverse("admin:catalog_product_change", args=[chin_chin.pk]),
        fields | {"category": str(dairy.pk)},
    )
    assert moved.status_code == 302, moved.content.decode()

    page.reload()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)


@pytest.mark.usefixtures("how_many")
def test_the_row_scrolls_sideways_and_the_page_does_not(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs")
    others = [f"Generated snack {number}" for number in range(1, 9)]
    for name in others:
        add("Snacks", name)

    open_product(page, puffs)

    row = cards(page, others)
    expect(row).to_have_count(8)
    tops = {round(box["y"]) for box in (link.bounding_box() for link in row.all()) if box}
    assert len(tops) == 1, "the row's cards sit on one line"
    first, last = row.first, row.last
    expect(first).to_be_in_viewport()
    expect(last).not_to_be_in_viewport()
    assert_fits_the_phone(page)

    first.hover()
    page.mouse.wheel(4000, 0)

    expect(last).to_be_in_viewport()
    assert page.evaluate("window.scrollX") == 0
    assert_fits_the_phone(page)
