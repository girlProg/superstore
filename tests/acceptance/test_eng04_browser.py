"""Acceptance tests for ticket ENG-04, browser tests in the checks, in board/features.yaml.

They hold while no shop screen exists yet: the shop's journeys arrive with its tickets.
"""

from decimal import Decimal

from django.urls import reverse
from playwright.sync_api import Page, expect

from apps.accounts.models import User
from apps.catalog.models import Category, Product

PASSPHRASE = "a-generated-passphrase-91"


def test_the_shop_opens_on_a_phone_screen_that_takes_taps(page: Page) -> None:
    response = page.goto("/")

    assert response is not None
    assert response.ok
    # FR-02 judges the shop on a screen 360 px wide.
    assert page.evaluate("window.innerWidth") == 360
    assert page.evaluate("navigator.maxTouchPoints") > 0


def test_staff_sign_in_on_a_phone_and_see_a_product_the_test_put_on_the_shelf(
    page: Page,
) -> None:
    User.objects.create_superuser("store.manager@example.test", "Generated Manager", PASSPHRASE)
    Product.objects.create(
        name="Cheese puffs",
        size="Big",
        price=Decimal("700.00"),
        category=Category.objects.create(name="Snacks"),
        stock_level=24,
    )

    page.goto(reverse("admin:catalog_product_changelist"))
    page.get_by_label("Email").fill("store.manager@example.test")
    page.get_by_label("Password").fill(PASSPHRASE)
    page.get_by_role("button", name="Log in").tap()

    expect(page.get_by_role("link", name="Cheese puffs")).to_be_visible()
