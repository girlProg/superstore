"""Browser tests for ticket FR-05, checkout and payment, in board/features.yaml.

They drive the screens as a customer does, without signing in, against reference picture
11 (its map, pin, priority slot, gift row and delivery photos are not built). Only the
customer-facing checkout screen is covered here: the staff screens that mark items
available, confirm an order and mark a bank transfer received have no reference picture
yet, so they are exercised only at the API level, in test_fr05_checkout.py.

- The basket screen (FR-04) gains a "Go to checkout" link or button, next to "Add items".
- "/checkout" has the heading "Checkout" and:
  - "Phone number", an exact-match labelled field, required.
  - "Street address", "Area" and "Landmark or directions", exact-match labelled fields;
    the landmark may be left blank.
  - the delivery slots GET /api/v1/delivery-slots/ offers, each a control named by its
    "HH:MM" start and end, such as "14:00" to "15:00"; tapping one picks it.
  - "Pay now" and "Confirm first", an exact-match choice of two; "Pay now" is the default.
  - "Paystack" and "Bank transfer", an exact-match choice of two.
  - "Email", an exact-match labelled field, shown only once "Confirm first" is picked, and
    required only then.
  - "Place order", a button fixed at the foot of the screen, that asks
    POST /api/v1/checkout/ as test_fr05_checkout.py describes and moves to the order page.
- The order page (the private link, reachable again after closing the app) shows the
  order's reference and its status in words: "Awaiting confirmation" is shown for
  "Confirm first"; otherwise, for "Bank transfer", "Awaiting payment" with the bank, the
  account name and the account number from the store settings; for "Paystack", a link
  "Continue to Paystack" whose address is the authorization_url Paystack (mocked, below)
  answered checkout with.

These tests are skipped until the build adds the checkout address. The switch never looks
at a screen, so a missing or broken screen fails.
"""

from __future__ import annotations

import json
import re
import threading
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any, ClassVar

import pytest
from django.urls import Resolver404, resolve
from playwright.sync_api import Page, expect
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django import Settings

CHECKOUT = "/api/v1/checkout/"
STORE = "/api/v1/store/"

_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = pytest.mark.skipif(not is_routed(CHECKOUT), reason="FR-05, checkout, is not built yet")


def add(category: str, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(
        name=name, category=Category.objects.get_or_create(name=category)[0], **values
    )


@pytest.fixture
def open_store() -> dict[str, str]:
    """Open every day, 00:00-23:59, so a delivery slot is always offered in the tests."""
    hours = {"opens": "00:00", "closes": "23:59"}
    client = APIClient()
    client.force_login(
        User.objects.create_superuser(
            "checkout.browser.manager@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    response = client.patch(STORE, {"opening_hours": dict.fromkeys(_DAYS, hours)}, format="json")
    assert response.status_code == 200, response.content
    return hours


@pytest.fixture
def bank_details() -> dict[str, str]:
    details = {
        "bank": "Generated Bank",
        "account_name": "Cost Cutters Supermarket",
        "account_number": "0123456789",
    }
    client = APIClient()
    client.force_login(
        User.objects.create_superuser(
            "checkout.browser.bank@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    response = client.patch(STORE, {"bank_transfer": details}, format="json")
    assert response.status_code == 200, response.content
    return details


class _Paystack(BaseHTTPRequestHandler):
    authorization_url: ClassVar[str] = "https://checkout.paystack.test/generated"

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        sent = json.loads(self.rfile.read(length)) if length else {}
        body = json.dumps(
            {
                "status": True,
                "data": {
                    "authorization_url": type(self).authorization_url,
                    "access_code": "generated-access-code",
                    "reference": sent.get("reference"),
                },
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        body = json.dumps({"status": True, "data": {"status": "failed", "amount": 0}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def paystack(settings: Settings) -> Iterator[None]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Paystack)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    settings.PAYSTACK_BASE_URL = f"http://127.0.0.1:{server.server_port}"
    settings.PAYSTACK_SECRET_KEY = "generated-paystack-secret-for-tests"
    try:
        yield
    finally:
        server.shutdown()
        thread.join()


def go_to_checkout(page: Page, product_name: str) -> None:
    page.goto("/")
    page.get_by_role("button", name=f"Add {product_name}", exact=True).tap()
    page.goto("/basket")
    control(page, "Go to checkout").tap()
    expect(page.get_by_role("heading", name="Checkout")).to_be_visible()


def control(page: Page, name: str) -> Any:  # noqa: ANN401
    return (
        page.get_by_role("button", name=name, exact=True)
        .or_(page.get_by_role("link", name=name, exact=True))
        .first
    )


def fill_address(page: Page) -> None:
    page.get_by_label("Phone number", exact=True).fill("+2348012345678")
    page.get_by_label("Street address", exact=True).fill("21 Ramsgreave Road")
    page.get_by_label("Area", exact=True).fill("Wilpshire")


def pick_a_slot(page: Page) -> None:
    page.get_by_role("radio").or_(page.get_by_role("button")).filter(
        has_text=re.compile(r"^\d{2}:\d{2}")
    ).first.tap()


def choose(page: Page, name: str) -> None:
    page.get_by_role("radio", name=name, exact=True).or_(
        page.get_by_role("button", name=name, exact=True)
    ).first.tap()


def assert_fits_the_phone(page: Page) -> None:
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def test_the_basket_screen_leads_to_checkout(page: Page, open_store: dict[str, str]) -> None:
    add("Snacks", "Cheese puffs")

    go_to_checkout(page, "Cheese puffs")

    assert_fits_the_phone(page)


def test_email_is_shown_and_required_only_for_confirm_first(
    page: Page, open_store: dict[str, str]
) -> None:
    add("Snacks", "Cheese puffs")
    go_to_checkout(page, "Cheese puffs")

    expect(page.get_by_label("Email", exact=True)).to_have_count(0)

    choose(page, "Confirm first")

    expect(page.get_by_label("Email", exact=True)).to_be_visible()
    fill_address(page)
    pick_a_slot(page)

    control(page, "Place order").tap()

    expect(
        page.get_by_role("alert").filter(has_text=re.compile("email", re.IGNORECASE))
    ).to_be_visible()


def test_pay_now_with_bank_transfer_shows_the_account_to_pay_into(
    page: Page, open_store: dict[str, str], bank_details: dict[str, str]
) -> None:
    add("Snacks", "Cheese puffs")
    go_to_checkout(page, "Cheese puffs")
    fill_address(page)
    pick_a_slot(page)
    choose(page, "Bank transfer")

    control(page, "Place order").tap()

    expect(page.get_by_text(re.compile("awaiting payment", re.IGNORECASE))).to_be_visible()
    body = page.locator("body")
    expect(body).to_contain_text(bank_details["bank"])
    expect(body).to_contain_text(bank_details["account_name"])
    expect(body).to_contain_text(bank_details["account_number"])
    assert_fits_the_phone(page)

    screen = page.url
    page.reload()
    assert page.url == screen
    expect(body).to_contain_text(bank_details["account_number"])


def test_pay_now_with_paystack_links_to_the_address_paystack_answered(
    page: Page, open_store: dict[str, str], paystack: None
) -> None:
    add("Snacks", "Cheese puffs")
    go_to_checkout(page, "Cheese puffs")
    fill_address(page)
    pick_a_slot(page)
    choose(page, "Paystack")

    control(page, "Place order").tap()

    link = page.get_by_role("link", name="Continue to Paystack", exact=True)
    expect(link).to_be_visible()
    assert link.get_attribute("href") == _Paystack.authorization_url


def test_confirm_first_shows_awaiting_confirmation_and_nothing_to_pay(
    page: Page, open_store: dict[str, str]
) -> None:
    add("Snacks", "Cheese puffs")
    go_to_checkout(page, "Cheese puffs")
    choose(page, "Confirm first")
    page.get_by_label("Email", exact=True).fill("shopper@example.test")
    fill_address(page)
    pick_a_slot(page)

    control(page, "Place order").tap()

    expect(page.get_by_text(re.compile("awaiting confirmation", re.IGNORECASE))).to_be_visible()
    expect(page.get_by_role("link", name="Continue to Paystack")).to_have_count(0)
    assert_fits_the_phone(page)


def test_the_order_page_is_reachable_again_by_its_own_link(
    page: Page, open_store: dict[str, str], bank_details: dict[str, str]
) -> None:
    add("Snacks", "Cheese puffs")
    go_to_checkout(page, "Cheese puffs")
    fill_address(page)
    pick_a_slot(page)
    choose(page, "Bank transfer")
    control(page, "Place order").tap()
    expect(page.get_by_text(bank_details["account_number"])).to_be_visible()

    link = page.url
    page.goto("/")
    page.goto(link)

    expect(page.get_by_text(bank_details["account_number"])).to_be_visible()
