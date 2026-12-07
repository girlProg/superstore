"""Edge cases on step 1's screens, tapped through in a real browser at phone width.

Intent: FR-02, FR-10 and FR-09 in board/features.yaml. The shop works on a screen
360 px wide, search matches part of a name, an out-of-stock product comes last,
kobo shows only when a price has it, the store's name, logo and hours come from
the settings, the shop screens only read, and only staff change anything.
"""

import re
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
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
NOWHERE = "00000000-0000-7000-8000-000000000000"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def staff_user() -> User:
    return User.objects.filter(email=STAFF_EMAIL).first() or User.objects.create_superuser(
        STAFF_EMAIL, "Generated Manager", PASSPHRASE
    )


def a_picture() -> bytes:
    content = BytesIO()
    Image.new("RGB", (400, 400), "orange").save(content, format="PNG")
    return content.getvalue()


def set_store(**changed: object) -> None:
    client = APIClient()
    client.force_login(staff_user())
    response = client.patch(STORE, changed, format="multipart" if "logo" in changed else "json")
    assert response.status_code == 200, response.content


def store_now() -> dict:
    return APIClient().get(STORE).json()


def week(opens: str, closes: str) -> dict[str, dict[str, str]]:
    return {day.lower(): {"opens": opens, "closes": closes} for day in DAYS}


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


def card(page: Page, name: str) -> Locator:
    return page.get_by_role("link").filter(has_text=name)


def search_for(page: Page, typed: str) -> None:
    box = page.get_by_role("searchbox")
    box.fill(typed)
    box.press("Enter")


def assert_fits_the_phone(page: Page) -> None:
    # window.innerWidth grows with a too-wide page on a phone, so it cannot be the limit.
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def sign_in(page: Page) -> None:
    staff_user()
    page.goto("/dashboard")
    page.get_by_label("Email").fill(STAFF_EMAIL)
    page.get_by_label("Password").fill(PASSPHRASE)
    page.get_by_role("button", name="Log in").tap()
    page.get_by_role("navigation").get_by_text("Store settings").tap()
    expect(page.get_by_label("Store name")).to_be_visible()


def test_the_longest_words_the_fields_take_still_fit_the_phone(page: Page) -> None:
    # No spaces, so nothing can wrap unless the screen breaks inside a word.
    name, size, category = "N" * 200, "S" * 50, "C" * 100
    product = add(category, name, size=size, price=Decimal("9999999999.99"), stock_level=0)
    set_store(name="M" * 100, address="A" * 255, opening_hours=week("07:30", "22:30"))
    set_store(logo=SimpleUploadedFile("logo.png", a_picture()))

    for address, shows in (
        ("/", page.get_by_role("heading", name=category)),
        (f"/category/{product.category_id}", page.get_by_role("heading", name=category)),
        ("/search?q=" + "N" * 150, card(page, name)),
        ("/search?q=" + "Q" * 300, page.get_by_text("Nothing on the shelf matches")),
        (f"/product/{product.pk}", page.get_by_role("heading", name=name)),
    ):
        page.goto(address)
        expect(shows).to_be_visible()
        assert_fits_the_phone(page)

    sign_in(page)
    assert_fits_the_phone(page)


def test_markup_typed_as_a_name_is_shown_as_words(page: Page) -> None:
    markup = "<img src=x onerror=alert(1)>"
    product = add(markup, f"{markup} puffs")
    set_store(name=f"{markup} market", address=markup)
    alerts: list[str] = []
    page.on("dialog", lambda dialog: (alerts.append(dialog.message), dialog.dismiss()))

    page.goto("/")
    expect(page.locator("header").first).to_contain_text(f"{markup} market")
    expect(page.get_by_role("heading", name=markup)).to_be_visible()

    page.goto(f"/product/{product.pk}")
    expect(page.get_by_role("heading", name=f"{markup} puffs")).to_be_visible()
    page.goto("/search?q=%3Cimg%20src%3Dx")
    expect(card(page, "puffs")).to_be_visible()
    page.wait_for_load_state("networkidle")

    assert alerts == []
    expect(page.locator("img[src='x']")).to_have_count(0)


# Each of these means something else inside a web address.
@pytest.mark.parametrize(
    ("typed", "name"),
    [
        ("& cream", "Cookies & cream"),
        ("#1", "Brand #1 rice"),
        ("2+1", "Soap 2+1 pack"),
        ("100%", "100% juice"),
        ("%20", "Label %20 test"),
        ("why?", "Why? snack"),
        ("a=b", "Mix a=b"),
        ("ẹ̀wà", "Ẹ̀wà flour"),
    ],
)
def test_search_finds_names_with_signs_that_web_addresses_use(
    page: Page, typed: str, name: str
) -> None:
    add("Snacks", name)
    add("Snacks", "Chin chin")
    page.goto("/")

    search_for(page, typed)

    expect(card(page, name)).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)
    expect(page.get_by_role("searchbox")).to_have_value(typed)

    page.reload()

    expect(card(page, name)).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)


def test_one_search_after_another_and_back_show_the_right_results(page: Page) -> None:
    add("Snacks", "Cheese puffs")
    add("Snacks", "Chin chin")
    page.goto("/")

    search_for(page, "puffs")
    expect(card(page, "Cheese puffs")).to_be_visible()
    search_for(page, "chin")
    expect(card(page, "Chin chin")).to_be_visible()
    expect(card(page, "Cheese puffs")).to_have_count(0)

    page.go_back()

    expect(page.get_by_role("searchbox")).to_have_value("puffs")
    expect(card(page, "Cheese puffs")).to_be_visible()
    expect(card(page, "Chin chin")).to_have_count(0)


def test_search_results_put_the_out_of_stock_product_last_and_hide_counts(page: Page) -> None:
    add("Snacks", "Apple mix", stock_level=0)
    add("Drinks", "Zobo mix", stock_level=8317)
    page.goto("/")

    search_for(page, "mix")

    cards = page.get_by_role("link").filter(has_text="mix")
    expect(cards).to_have_text([re.compile("Zobo mix"), re.compile("Apple mix")])
    expect(card(page, "Apple mix")).to_contain_text("Out of stock")
    expect(page.locator("body")).not_to_contain_text(re.compile("8,?317"))


@pytest.mark.parametrize(
    ("price", "shown"),
    [
        ("0.01", "0.01"),
        ("700.05", "700.05"),
        ("700.50", "700.50"),
        ("1000.00", "1,000"),
        ("1000000.10", "1,000,000.10"),
        ("9999999999.99", "9,999,999,999.99"),
    ],
)
def test_a_price_is_shown_exactly(page: Page, price: str, shown: str) -> None:
    product = add("Snacks", "Cheese puffs", price=Decimal(price))
    exactly = re.compile(rf"^₦{re.escape(shown)}$")

    page.goto(f"/category/{product.category_id}")
    expect(card(page, "Cheese puffs").locator("span").filter(has_text=exactly)).to_have_count(1)

    page.goto(f"/product/{product.pk}")
    expect(page.locator("span").filter(has_text=exactly)).to_have_count(1)


@pytest.mark.parametrize(
    ("address", "words"),
    [
        (f"/product/{NOWHERE}", "This product is not on the shelf"),
        ("/product/chin-chin", "This product is not on the shelf"),
        (f"/category/{NOWHERE}", "This category is not on the shelf"),
        ("/category/snacks", "This category is not on the shelf"),
    ],
)
def test_an_address_for_nothing_says_so_and_leads_back_into_the_shop(
    page: Page, address: str, words: str
) -> None:
    add("Snacks", "Cheese puffs")

    page.goto(address)
    expect(page.get_by_text(words)).to_be_visible()
    assert_fits_the_phone(page)

    page.get_by_role("button", name=re.compile("Close|Back")).tap()

    expect(card(page, "Cheese puffs")).to_be_visible()


def test_closing_a_product_opened_from_a_shared_address_stays_in_the_shop(page: Page) -> None:
    product = add("Snacks", "Cheese puffs")
    page.goto("about:blank")
    page.goto(f"/product/{product.pk}")
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()

    page.get_by_role("button", name="Close").tap()

    expect(card(page, "Cheese puffs")).to_be_visible()
    assert page.url.rstrip("/").count("/") == 2


def test_closing_a_product_goes_back_to_the_screen_it_was_opened_from(page: Page) -> None:
    add("Snacks", "Cheese puffs")
    page.goto("/")
    search_for(page, "puffs")
    card(page, "Cheese puffs").tap()
    expect(page.get_by_role("heading", name="Cheese puffs")).to_be_visible()

    page.get_by_role("button", name="Close").tap()

    expect(page.get_by_role("searchbox")).to_have_value("puffs")
    expect(card(page, "Cheese puffs")).to_be_visible()


def test_a_shop_with_nothing_on_the_shelf_says_so(page: Page) -> None:
    Category.objects.create(name="Snacks")

    page.goto("/")

    expect(page.get_by_text("There are no products on the shelf yet.")).to_be_visible()
    expect(page.get_by_role("link", name="Snacks")).to_have_count(0)
    assert_fits_the_phone(page)


# Each day has hours of its own, so showing another day's cannot pass.
TODAY = [
    "1 am to 10:15 am",
    "2 am to 11:15 am",
    "3 am to 12:15 pm",
    "4 am to 1:15 pm",
    "5 am to 2:15 pm",
    "6 am to 3:15 pm",
    "7 am to 4:15 pm",
]


@pytest.mark.parametrize("day", range(7), ids=DAYS)
def test_the_home_screen_shows_the_hours_of_today(page: Page, day: int) -> None:
    hours = {
        name.lower(): {"opens": f"0{number + 1}:00", "closes": f"1{number}:15"}
        for number, name in enumerate(DAYS)
    }
    set_store(name="Generated Market", opening_hours=hours)
    # 7 December 2026 is a Monday. Half past midnight there is still the day before in UTC.
    page.clock.set_fixed_time(datetime(2026, 12, 7 + day, 0, 30, tzinfo=ZoneInfo("Africa/Lagos")))

    page.goto("/")

    expect(page.locator("header").first).to_contain_text(f"Open today {TODAY[day]}")


def test_a_week_with_a_gap_saves_nothing_from_the_form(page: Page) -> None:
    set_store(name="Generated Market", opening_hours=week("07:00", "22:00"))
    before = store_now()
    sign_in(page)

    page.get_by_label("Store name").fill("Half saved market")
    page.get_by_label("Logo").set_input_files(
        files=[{"name": "logo.png", "mimeType": "image/png", "buffer": a_picture()}]
    )
    page.get_by_label("Sunday closes").fill("")
    page.get_by_role("button", name="Save").tap()

    expect(page.get_by_role("status")).to_contain_text(
        "Give an opening and a closing time for every day."
    )
    assert store_now() == before


def test_a_refused_logo_saves_nothing_from_the_form(page: Page) -> None:
    set_store(name="Generated Market")
    before = store_now()
    sign_in(page)

    page.get_by_label("Store name").fill("Half saved market")
    page.get_by_label("Logo").set_input_files(
        files=[{"name": "logo.png", "mimeType": "image/png", "buffer": b"not a picture"}]
    )
    page.get_by_role("button", name="Save").tap()

    expect(page.get_by_role("status")).to_contain_text("The change was not saved.")
    expect(page.get_by_label("Store name")).to_have_value("Half saved market")
    assert store_now() == before


def test_a_save_after_the_sign_in_has_ended_is_refused_and_says_why(page: Page) -> None:
    set_store(name="Generated Market")
    before = store_now()
    sign_in(page)

    page.context.clear_cookies()
    page.get_by_label("Store name").fill("Saved by nobody")
    page.get_by_role("button", name="Save").tap()

    expect(page.get_by_role("status")).to_contain_text("Your sign-in has ended.")
    assert store_now() == before

    page.reload()
    page.wait_for_url(re.compile(re.escape(reverse("admin:login"))))


def test_staff_who_lose_the_right_are_sent_to_sign_in(page: Page) -> None:
    sign_in(page)

    User.objects.filter(email=STAFF_EMAIL).update(is_superuser=False)
    page.goto("/dashboard/store")

    page.wait_for_url(re.compile(re.escape(reverse("admin:login"))))
    expect(page.get_by_label("Store name")).to_have_count(0)


def test_staff_save_twice_then_take_the_logo_away(page: Page) -> None:
    set_store(name="Generated Market", opening_hours=week("07:00", "22:00"))
    sign_in(page)
    header = page.locator("header").first
    status = page.get_by_role("status")

    page.get_by_label("Logo").set_input_files(
        files=[{"name": "logo.png", "mimeType": "image/png", "buffer": a_picture()}]
    )
    page.get_by_role("button", name="Save").tap()
    expect(status).to_contain_text("Saved.")
    expect(header.get_by_role("img", name="Generated Market")).to_be_visible()
    first_logo = store_now()["logo"]
    page.get_by_label("Store name").fill("Second Generated Market")
    page.get_by_role("button", name="Save").tap()
    expect(status).to_contain_text("Saved.")
    # The file already sent is not sent again.
    assert store_now()["logo"] == first_logo

    page.get_by_label("Remove the current logo").check()
    page.get_by_role("button", name="Save").tap()

    expect(status).to_contain_text("Saved.")
    expect(header.get_by_role("img")).to_have_count(0)
    expect(header).to_contain_text("Second Generated Market")
    assert store_now()["logo"] is None
    assert store_now()["opening_hours"] == week("07:00", "22:00")
