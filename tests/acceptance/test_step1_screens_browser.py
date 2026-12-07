"""Browser tests for tickets FR-02, FR-10 and FR-09 in board/features.yaml.

They drive the screens as a person does, so the build provides what a person can
see or a screen reader can name:

- "/" is the home screen. Its header (<header>) carries the header colour and shows
  the logo as an image named after the store, or the store's name in text when
  there is no logo. The screen shows today's opening hours.
- Search is a search box (input type="search") on the home screen; Enter shows the results.
- Each category's name is, or is inside, a link to that category's screen.
- Each product card is one link holding the name, size, price and out-of-stock mark.
  It opens the product page, whose heading is the product's name.
- "/dashboard" is the staff dashboard, with a menu (<nav>) holding "Store settings".
  That section has fields labelled "Store name", "Address", "Header colour" (a
  select with the values red, green and white), "<Day> opens" and "<Day> closes"
  for each day, and a "Save" button.

Store settings are seeded through /api/v1/store/, as test_fr10_store_settings.py describes.

Each test is skipped until the backend holds what it needs. The switch never looks
at a screen, so a missing or broken screen fails.
"""

import re
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import Resolver404, resolve, reverse
from PIL import Image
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
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

# Red is the logo's red as the owner approved it; FR-10 states green.
HEADER_COLOURS = {
    "red": "rgb(214, 66, 60)",
    "green": "rgb(42, 127, 67)",
    "white": "rgb(255, 255, 255)",
}


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


HAS_STORE = apps.is_installed("apps.store") or is_routed(STORE)
HAS_SHELF = is_routed("/api/v1/categories/") or is_routed("/api/v1/products/")

shop = pytest.mark.skipif(not HAS_SHELF, reason="FR-02, browse and search, is not built yet")
# FR-10's values show on FR-02's home screen, and the dashboard is drawn in the shop's
# look, so both need the whole of step 1.
step_one = pytest.mark.skipif(
    not (HAS_STORE and HAS_SHELF), reason="Step 1 of the shop window is not built yet"
)


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def staff_user() -> User:
    return User.objects.create_superuser(STAFF_EMAIL, "Generated Manager", PASSPHRASE)


def picture(width: int, height: int, name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (width, height), "orange").save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def week(opens: str, closes: str) -> dict[str, dict[str, str]]:
    return {day.lower(): {"opens": opens, "closes": closes} for day in DAYS}


def set_store(**changed: object) -> None:
    client = APIClient()
    client.force_login(User.objects.filter(email=STAFF_EMAIL).first() or staff_user())
    response = client.patch(STORE, changed, format="multipart" if "logo" in changed else "json")
    assert response.status_code == 200, response.content


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def open_category(page: Page, name: str) -> None:
    page.goto("/")
    page.get_by_role("link", name=re.compile(re.escape(name))).first.tap()


def search(page: Page, typed: str) -> None:
    page.goto("/")
    page.get_by_role("searchbox").fill(typed)
    page.get_by_role("searchbox").press("Enter")


def assert_fits_the_phone(page: Page) -> None:
    # window.innerWidth grows with a too-wide page on a phone, so it cannot be the limit.
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def loaded_width(image: Locator) -> int:
    expect(image).to_be_visible()
    image.evaluate("element => element.decode()")
    return image.evaluate("element => element.naturalWidth")


@shop
def test_a_visitor_browses_a_category_and_opens_a_product(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("700.50"))
    add("Dairy and eggs", "Evaporated milk", size="160 g")

    open_category(page, "Snacks")

    expect(card(page, "Cheese puffs")).to_contain_text("700.50")
    expect(card(page, "Cheese puffs")).to_contain_text("Big")
    expect(card(page, "Evaporated milk")).to_have_count(0)
    assert_fits_the_phone(page)

    card(page, "Cheese puffs").tap()

    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    expect(page.get_by_text("700.50")).to_be_visible()
    expect(page.get_by_text("Big", exact=True).first).to_be_visible()
    expect(page.get_by_text("Out of stock")).to_have_count(0)
    assert_fits_the_phone(page)


@shop
def test_a_visitor_finds_a_product_by_typing_part_of_its_name(page: Page) -> None:
    add("Snacks", "Cheese puffs")
    add("Snacks", "Chin chin")

    search(page, "PUFF")

    expect(card(page, "Cheese puffs")).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)
    assert_fits_the_phone(page)

    card(page, "Cheese puffs").tap()

    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()


@shop
def test_a_price_without_kobo_shows_none(page: Page) -> None:
    add("Snacks", "Cheese puffs", price=Decimal("700.00"))

    open_category(page, "Snacks")

    expect(card(page, "Cheese puffs")).to_contain_text("700")
    expect(card(page, "Cheese puffs")).not_to_contain_text("700.")


@shop
def test_an_out_of_stock_product_is_marked_last_and_shows_no_count(page: Page) -> None:
    # The finished product sorts first by name, so only its stock level can move it.
    add("Snacks", "Almonds", stock_level=0)
    add("Snacks", "Chin chin", stock_level=8317)
    in_order = re.compile("Almonds|Chin chin")

    for screen in ("home", "category"):
        if screen == "home":
            page.goto("/")
        else:
            open_category(page, "Snacks")
        cards = page.get_by_role("link").filter(has_text=in_order)
        expect(cards).to_have_text([re.compile("Chin chin"), re.compile("Almonds")])
        expect(card(page, "Almonds")).to_contain_text("Out of stock")
        expect(card(page, "Chin chin")).not_to_contain_text("Out of stock")
        expect(page.locator("body")).not_to_contain_text(re.compile("8,?317"))

    card(page, "Almonds").tap()
    expect(page.get_by_role("heading", name="Almonds")).to_be_visible()
    expect(page.get_by_text("Out of stock")).to_be_visible()

    open_category(page, "Snacks")
    card(page, "Chin chin").tap()
    expect(page.get_by_role("heading", name="Chin chin")).to_be_visible()
    expect(page.locator("body")).not_to_contain_text(re.compile("8,?317"))


@shop
def test_a_photo_shows_as_a_small_copy_and_a_product_without_one_shows_a_named_tile(
    page: Page,
) -> None:
    add("Snacks", "Cheese puffs", photo=picture(3000, 3000, "puffs.png"))
    add("Snacks", "Chin chin")

    open_category(page, "Snacks")

    assert 0 < loaded_width(card(page, "Cheese puffs").locator("img")) <= 1080
    plain = card(page, "Chin chin")
    expect(plain.locator("img")).to_have_count(0)
    # Once on the tile that stands for the photo, once under it.
    expect(plain.get_by_text("Chin chin", exact=True)).to_have_count(2)

    card(page, "Cheese puffs").tap()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    assert 0 < loaded_width(page.get_by_role("img", name=re.compile("Cheese puffs"))) <= 1080


@shop
def test_the_shop_screens_only_read_and_download_no_font(page: Page) -> None:
    add("Snacks", "Cheese puffs")
    writes: list[str] = []
    fonts: list[str] = []
    page.on(
        "request",
        lambda request: (
            writes.append(f"{request.method} {request.url}")
            if request.method not in ("GET", "HEAD", "OPTIONS")
            else None
        ),
    )
    page.on(
        "request",
        lambda request: fonts.append(request.url) if request.resource_type == "font" else None,
    )

    open_category(page, "Snacks")
    card(page, "Cheese puffs").tap()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()
    search(page, "puff")
    expect(card(page, "Cheese puffs")).to_be_visible()
    page.wait_for_load_state("networkidle")

    assert writes == []
    assert fonts == []


@step_one
@pytest.mark.parametrize("colour", ["red", "green", "white"])
def test_the_home_screen_wears_the_name_and_header_colour_from_the_settings(
    page: Page, colour: str
) -> None:
    set_store(name="Generated Market", look={"header": colour})

    page.goto("/")

    header = page.locator("header").first
    expect(header).to_contain_text("Generated Market")
    expect(header).to_have_css("background-color", HEADER_COLOURS[colour])
    assert_fits_the_phone(page)


@step_one
def test_changed_settings_replace_the_old_name_and_hours_on_the_home_screen(page: Page) -> None:
    body = page.locator("body")
    set_store(name="Generated Market", opening_hours=week("07:00", "22:00"))
    page.goto("/")
    expect(body).to_contain_text("Generated Market")
    expect(body).to_contain_text(re.compile(r"\b0?7(:00)?\b.*(\b10(:00)?\s*[pP]|\b22:00)"))

    set_store(name="Second Generated Market", opening_hours=week("09:30", "18:00"))
    page.reload()

    expect(body).to_contain_text("Second Generated Market")
    expect(body).to_contain_text(re.compile(r"\b0?9:30\b.*(\b6(:00)?\s*[pP]|\b18:00)"))
    expect(body).not_to_contain_text(re.compile(r"\b22:00|\b10(:00)?\s*[pP]"))


@step_one
def test_a_logo_from_the_settings_shows_in_the_header(page: Page) -> None:
    set_store(name="Generated Market")
    set_store(logo=picture(600, 600, "logo.png"))

    page.goto("/")

    logo = page.locator("header").first.get_by_role("img", name="Generated Market")
    assert loaded_width(logo) > 0


@step_one
@pytest.mark.parametrize("signed_in", [False, True], ids=["visitor", "customer"])
def test_someone_who_is_not_staff_is_sent_to_sign_in(
    page: Page, base_url: str, *, signed_in: bool
) -> None:
    if signed_in:
        client = Client()
        client.force_login(
            User.objects.create_user("customer@example.test", "Generated Customer", PASSPHRASE)
        )
        page.context.add_cookies(
            [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": base_url}]
        )

    page.goto("/dashboard")

    page.wait_for_url(re.compile(re.escape(reverse("admin:login"))))
    expect(page.get_by_label("Password")).to_be_visible()
    expect(page.get_by_text("Store settings")).to_have_count(0)


@step_one
def test_staff_change_the_store_in_the_dashboard_and_the_shop_shows_it(page: Page) -> None:
    staff_user()

    page.goto("/dashboard")
    page.get_by_label("Email").fill(STAFF_EMAIL)
    page.get_by_label("Password").fill(PASSPHRASE)
    page.get_by_role("button", name="Log in").tap()
    page.get_by_role("navigation").get_by_text("Store settings").tap()
    page.get_by_label("Store name").fill("Generated Market")
    page.get_by_label("Address").fill("1 Generated Road")
    page.get_by_label("Header colour").select_option("green")
    for day in DAYS:
        page.get_by_label(f"{day} opens").fill("09:30")
        page.get_by_label(f"{day} closes").fill("18:00")
    assert_fits_the_phone(page)
    with page.expect_response(
        lambda response: response.url.endswith(STORE) and response.request.method == "PATCH"
    ) as saved:
        page.get_by_role("button", name="Save").tap()
    assert saved.value.ok

    expect(page.locator("header").first).to_have_css("background-color", HEADER_COLOURS["green"])
    expect(page.locator("header").first).to_contain_text("Generated Market")

    page.context.clear_cookies()
    page.goto("/")

    header = page.locator("header").first
    expect(header).to_contain_text("Generated Market")
    expect(header).to_have_css("background-color", HEADER_COLOURS["green"])
    expect(page.locator("body")).to_contain_text(
        re.compile(r"\b0?9:30\b.*(\b6(:00)?\s*[pP]|\b18:00)")
    )
