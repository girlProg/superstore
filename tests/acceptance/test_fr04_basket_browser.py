"""Browser tests for ticket FR-04, basket, in board/features.yaml.

They drive the screens as a customer does, without signing in, so the build provides what
a person can see or a screen reader can name:

- Each product card that is in stock has a button "Add <name>" (the round plus on its
  photo), outside the card's link. Once the product is in the basket the card shows, in
  its place, a button "Remove one <name>", the quantity in an element labelled
  "Quantity of <name>", and the "Add <name>" button. Tapping them changes the basket and
  stays on the screen.
- The product page has the quantity in an element labelled "Quantity", buttons "One more"
  and "One fewer", and an "Add to basket" button fixed at the foot of the screen.
- The home screen has a basket button: a link or button whose name starts with "Basket"
  and holds the count of items. It opens "/basket".
- "/basket" has the heading "Basket". Each item is a list item holding the product's photo,
  name, price and missing-item choice, and the same buttons and quantity as a card, except
  that at a quantity of 1 the minus is a bin, a button "Remove <name>". The screen has an
  "Add items" link or button back to the shop, and "Subtotal" followed by the amount.
- A missing-item choice shows in the shop's words. Tapping the choice shown offers the
  three choices, in the item or in a dialog, and tapping one picks it.
- The basket screen asks POST /api/v1/basket/ for prices with what the phone holds, as
  test_fr04_basket.py describes.

These tests are skipped until the build adds that address. The switch never looks at a
screen, so a missing or broken screen fails.
"""

import re
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from PIL import Image
from playwright.sync_api import Locator, Page, expect

from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings
    from pytest_playwright.pytest_playwright import CreateContextCallback

BASKET = "/api/v1/basket/"
SWAP = "Swap for something similar"
REFUND = "Leave it out and refund me"
ASK = "Ask me first"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = pytest.mark.skipif(not is_routed(BASKET), reason="FR-04, basket, is not built yet")


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def picture(name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (600, 600), "orange").save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def plus(page: Page, name: str) -> Locator:
    return page.get_by_role("button", name=f"Add {name}", exact=True)


def minus(page: Page, name: str) -> Locator:
    return page.get_by_role("button", name=f"Remove one {name}", exact=True)


def bin_button(page: Page, name: str) -> Locator:
    return page.get_by_role("button", name=f"Remove {name}", exact=True)


def quantity(page: Page, name: str) -> Locator:
    return page.get_by_label(f"Quantity of {name}", exact=True)


def control(page: Page, name: str) -> Locator:
    return (
        page.get_by_role("button", name=name, exact=True)
        .or_(page.get_by_role("link", name=name, exact=True))
        .first
    )


def basket_button(page: Page, count: int) -> Locator:
    name = re.compile(rf"^Basket\D*\b{count}\b")
    return page.get_by_role("link", name=name).or_(page.get_by_role("button", name=name)).first


def item(page: Page, name: str) -> Locator:
    return page.get_by_role("listitem").filter(has_text=name)


def open_category(page: Page, name: str) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(name))).first.tap()


def choose(page: Page, name: str, shown: str, wanted: str) -> None:
    item(page, name).get_by_text(shown, exact=True).tap()
    offered = item(page, name).or_(page.get_by_role("dialog"))
    offered.get_by_text(wanted, exact=True).first.tap()
    expect(item(page, name)).to_contain_text(wanted)


def choices_held(page: Page) -> dict[str, str]:
    """Reload the screen and read the choices the phone sends for its prices."""
    with page.expect_request(
        lambda request: request.url.endswith(BASKET) and request.method == "POST"
    ) as sent:
        page.reload()
    held = sent.value.post_data_json["items"]
    names = {str(id): name for id, name in Product.objects.values_list("id", "name")}
    return {names[line["product"]]: line["missing_item_choice"] for line in held}


def subtotal(amount: str) -> re.Pattern[str]:
    return re.compile(rf"Subtotal\D*{re.escape(amount)}(?![\d.])")


def assert_fits_the_phone(page: Page) -> None:
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def assert_at_the_foot_of_the_screen(page: Page, element: Locator) -> None:
    assert page.viewport_size is not None
    height = page.viewport_size["height"]
    box = element.bounding_box()
    assert box is not None
    assert height * 0.75 <= box["y"] and box["y"] + box["height"] <= height, box


def test_the_plus_on_a_card_adds_one_and_becomes_minus_quantity_and_plus(page: Page) -> None:
    add("Snacks", "Cheese puffs", photo=picture("puffs.png"))
    add("Snacks", "Chin chin")
    open_category(page, "Snacks")
    screen = page.url

    plus(page, "Cheese puffs").tap()

    expect(quantity(page, "Cheese puffs")).to_have_text("1")
    expect(minus(page, "Cheese puffs").or_(bin_button(page, "Cheese puffs"))).to_be_visible()
    expect(plus(page, "Cheese puffs")).to_be_visible()
    expect(quantity(page, "Chin chin")).to_have_count(0)
    assert page.url == screen
    assert_fits_the_phone(page)

    plus(page, "Cheese puffs").tap()
    expect(quantity(page, "Cheese puffs")).to_have_text("2")

    minus(page, "Cheese puffs").tap()
    expect(quantity(page, "Cheese puffs")).to_have_text("1")

    minus(page, "Cheese puffs").or_(bin_button(page, "Cheese puffs")).first.tap()
    expect(quantity(page, "Cheese puffs")).to_have_count(0)
    expect(minus(page, "Cheese puffs")).to_have_count(0)
    expect(plus(page, "Cheese puffs")).to_be_visible()
    assert page.url == screen


def test_an_out_of_stock_product_cannot_be_added(page: Page) -> None:
    add("Snacks", "Almonds", stock_level=0)
    add("Snacks", "Chin chin")

    open_category(page, "Snacks")

    expect(card(page, "Almonds")).to_contain_text("Out of stock")
    expect(plus(page, "Chin chin")).to_be_visible()
    expect(plus(page, "Almonds")).to_have_count(0)

    card(page, "Almonds").tap()

    expect(page.get_by_role("heading", name="Almonds")).to_be_visible()
    expect(page.get_by_text("Out of stock")).to_be_visible()
    expect(page.get_by_role("button", name="Add to basket")).to_have_count(0)


def test_the_product_page_adds_the_quantity_chosen(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("150.50"), photo=picture("puffs.png"))
    open_category(page, "Snacks")
    card(page, "Cheese puffs").tap()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    chosen = page.get_by_label("Quantity", exact=True)
    add_to_basket = page.get_by_role("button", name="Add to basket", exact=True)
    expect(chosen).to_have_text(re.compile(r"^\s*\d+\s*$"))
    start = int(chosen.inner_text())

    assert_at_the_foot_of_the_screen(page, add_to_basket)
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    assert_at_the_foot_of_the_screen(page, add_to_basket)
    page.get_by_role("button", name="One more", exact=True).tap()
    page.get_by_role("button", name="One more", exact=True).tap()
    expect(chosen).to_have_text(str(start + 2))
    page.get_by_role("button", name="One fewer", exact=True).tap()
    expect(chosen).to_have_text(str(start + 1))
    assert_fits_the_phone(page)
    add_to_basket.tap()

    page.goto("/basket")

    expect(page.get_by_role("heading", name="Basket")).to_be_visible()
    expect(quantity(page, "Cheese puffs")).to_have_text(str(start + 1))


def test_the_basket_screen_shows_each_item_and_the_subtotal_from_the_shelf(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("150.50"), photo=picture("puffs.png"))
    add("Snacks", "Chin chin", price=Decimal("200.00"), photo=picture("chin.png"))
    page.goto("/")
    plus(page, "Cheese puffs").tap()
    plus(page, "Chin chin").tap()

    basket_button(page, 2).tap()

    page.wait_for_url(re.compile(r"/basket/?$"))
    expect(page.get_by_role("heading", name="Basket")).to_be_visible()
    body = page.locator("body")
    for name, price in (("Cheese puffs", "150.50"), ("Chin chin", "200")):
        expect(item(page, name)).to_contain_text(name)
        expect(item(page, name)).to_contain_text(price)
        expect(item(page, name)).to_contain_text(SWAP)
        expect(item(page, name).get_by_role("img")).to_be_visible()
        expect(quantity(page, name)).to_have_text("1")
    expect(body).to_contain_text(subtotal("350.50"))
    assert_fits_the_phone(page)

    plus(page, "Cheese puffs").tap()

    expect(quantity(page, "Cheese puffs")).to_have_text("2")
    expect(body).to_contain_text(subtotal("501"))


def test_minus_at_one_becomes_a_bin_that_removes_the_item(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("150.50"))
    add("Snacks", "Chin chin", price=Decimal("200.00"))
    page.goto("/")
    plus(page, "Cheese puffs").tap()
    plus(page, "Cheese puffs").tap()
    plus(page, "Chin chin").tap()
    page.goto("/basket")
    body = page.locator("body")

    expect(minus(page, "Cheese puffs")).to_be_visible()
    expect(bin_button(page, "Cheese puffs")).to_have_count(0)
    minus(page, "Cheese puffs").tap()

    expect(quantity(page, "Cheese puffs")).to_have_text("1")
    expect(minus(page, "Cheese puffs")).to_have_count(0)
    expect(bin_button(page, "Cheese puffs")).to_be_visible()
    bin_button(page, "Cheese puffs").tap()

    expect(item(page, "Cheese puffs")).to_have_count(0)
    expect(item(page, "Chin chin")).to_be_visible()
    expect(body).to_contain_text(subtotal("200"))
    page.reload()
    expect(item(page, "Chin chin")).to_be_visible()
    expect(item(page, "Cheese puffs")).to_have_count(0)


def test_each_item_keeps_its_own_missing_item_choice(page: Page) -> None:
    add("Snacks", "Cheese puffs")
    add("Snacks", "Chin chin")
    add("Snacks", "Plantain chips")
    page.goto("/")
    for name in ("Cheese puffs", "Chin chin", "Plantain chips"):
        plus(page, name).tap()
    page.goto("/basket")
    expect(item(page, "Plantain chips")).to_be_visible()

    assert choices_held(page) == {
        "Cheese puffs": "swap",
        "Chin chin": "swap",
        "Plantain chips": "swap",
    }

    choose(page, "Chin chin", SWAP, REFUND)
    choose(page, "Plantain chips", SWAP, ASK)

    assert choices_held(page) == {
        "Cheese puffs": "swap",
        "Chin chin": "refund",
        "Plantain chips": "ask",
    }
    expect(item(page, "Chin chin")).to_contain_text(REFUND)
    expect(item(page, "Plantain chips")).to_contain_text(ASK)

    choose(page, "Chin chin", REFUND, SWAP)

    assert choices_held(page)["Chin chin"] == "swap"


def test_add_items_goes_back_to_the_shop(page: Page) -> None:
    add("Snacks", "Chin chin")
    page.goto("/")
    plus(page, "Chin chin").tap()
    page.goto("/basket")

    control(page, "Add items").tap()

    expect(page).not_to_have_url(re.compile(r"/basket/?$"))
    expect(card(page, "Chin chin")).to_be_visible()
    expect(quantity(page, "Chin chin")).to_have_text("1")


def test_the_basket_survives_closing_the_app(
    page: Page, new_context: CreateContextCallback
) -> None:
    add("Snacks", "Cheese puffs")
    add("Snacks", "Chin chin")
    page.goto("/")
    plus(page, "Cheese puffs").tap()
    plus(page, "Chin chin").tap()
    page.goto("/basket")
    choose(page, "Chin chin", SWAP, ASK)
    kept = page.context.storage_state(indexed_db=True)

    # The phone keeps what its browser stores; a cookie that ties it to the server does not count.
    reopened = new_context(storage_state={**kept, "cookies": []}).new_page()
    reopened.goto("/")

    expect(basket_button(reopened, 2)).to_be_visible()
    basket_button(reopened, 2).tap()
    expect(quantity(reopened, "Cheese puffs")).to_have_text("1")
    expect(quantity(reopened, "Chin chin")).to_have_text("1")
    assert choices_held(reopened) == {"Cheese puffs": "swap", "Chin chin": "ask"}


def test_prices_on_the_basket_screen_come_from_the_shelf_not_the_phone(page: Page) -> None:
    puffs = add("Snacks", "Cheese puffs", price=Decimal("357.25"))
    page.goto("/")
    plus(page, "Cheese puffs").tap()
    page.goto("/basket")
    body = page.locator("body")
    expect(item(page, "Cheese puffs")).to_contain_text("357.25")

    # Whatever the phone stores, a price it kept is changed here; the screen must not show it.
    page.evaluate(
        """() => {
            for (const key of Object.keys(localStorage)) {
                localStorage.setItem(key, localStorage.getItem(key).replaceAll("357.25", "1.25"));
            }
        }"""
    )
    page.reload()
    expect(item(page, "Cheese puffs")).to_contain_text("357.25")
    expect(body).to_contain_text(subtotal("357.25"))
    expect(body).not_to_contain_text("1.25")

    puffs.price = Decimal("412.75")
    puffs.save()
    page.reload()

    expect(item(page, "Cheese puffs")).to_contain_text("412.75")
    expect(body).to_contain_text(subtotal("412.75"))
    expect(body).not_to_contain_text("357.25")
