"""Browser tests for ticket FR-11, promo banners on the home screen, in
board/features.yaml.

The home screen gains a row of promo banner cards, above the categories row, as reference
picture 01 draws it. Each current banner is a card holding its picture and its words; a
banner outside its dates does not show. The row scrolls sideways, like the other rows on
the home screen (FR-15's similar items, for one).

Banners are seeded through the Banner model, as test_fr11_promo_banners.py describes.

These tests are skipped until GET /api/v1/banners/ is routed.
"""

import re
from datetime import date, timedelta
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from django.utils import timezone
from PIL import Image
from playwright.sync_api import Locator, Page, expect

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

BANNERS = "/api/v1/banners/"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not is_routed(BANNERS), reason="FR-11, promo banners, is not built yet"
)


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def banner_model() -> type:
    from apps.store.models import Banner  # noqa: PLC0415

    return Banner


def picture(name: str) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (1200, 600), "orange").save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def today() -> date:
    return timezone.localdate()


def add(words: str, *, starts: date, ends: date, position: int = 0) -> None:
    banner_model().objects.create(
        words=words,
        picture=picture(f"{words}.png"),
        starts=starts,
        ends=ends,
        position=position,
    )


def banner_card(page: Page, words: str) -> Locator:
    return page.get_by_text(words, exact=False)


def banner_image(page: Page, words: str) -> Locator:
    # Named after the banner's words, as a product photo is named after the product.
    return page.get_by_role("img", name=re.compile(re.escape(words)))


def loaded_width(image: Locator) -> int:
    expect(image).to_be_visible()
    image.evaluate("element => element.decode()")
    return image.evaluate("element => element.naturalWidth")


def assert_fits_the_phone(page: Page) -> None:
    # window.innerWidth grows with a too-wide page on a phone, so it cannot be the limit.
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def test_a_current_banner_shows_with_its_picture_and_words(page: Page) -> None:
    add("Get 5% off your next order", starts=today(), ends=today())

    page.goto("/")

    expect(banner_card(page, "Get 5% off your next order")).to_be_visible()
    assert loaded_width(banner_image(page, "Get 5% off your next order")) > 0
    assert_fits_the_phone(page)


def test_a_banner_outside_its_dates_does_not_show(page: Page) -> None:
    add(
        "Still to come",
        starts=today() + timedelta(days=1),
        ends=today() + timedelta(days=5),
    )
    add(
        "Already past",
        starts=today() - timedelta(days=5),
        ends=today() - timedelta(days=1),
    )

    page.goto("/")

    expect(banner_card(page, "Still to come")).to_have_count(0)
    expect(banner_card(page, "Already past")).to_have_count(0)


def test_banners_show_in_the_order_staff_set(page: Page) -> None:
    add("First banner", starts=today(), ends=today(), position=1)
    add("Second banner", starts=today(), ends=today(), position=2)

    page.goto("/")

    cards = page.get_by_text(re.compile("First banner|Second banner"))
    expect(cards).to_have_count(2)
    tops = [box["x"] for box in (card.bounding_box() for card in cards.all()) if box]
    assert tops == sorted(tops)
    assert_fits_the_phone(page)
