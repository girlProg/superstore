"""Acceptance tests for ticket FR-11, promo banners on the home screen, in
board/features.yaml.

The build adds a Banner: id, picture (an image, required), words (text, required), starts
and ends (dates, both required) and position (a whole number, staff's own order, lowest
first). Staff add, change and remove banners through the admin, since no dashboard screen
is given for them (only their shop-side look, reference picture 01).

GET /api/v1/banners/ answers [{"id", "picture", "words"}], open to anyone, holding only the
banners whose dates include today, judged by the server's local date (settings.TIME_ZONE),
ordered by `position`. "picture" is a media address, sent as a small copy the way a
product's photo already is (FR-02's photo test shows the bound: never more than 1080 px on
its longest side).

These tests are skipped until GET /api/v1/banners/ is routed.
"""

from datetime import date, timedelta
from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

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


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not is_routed(BANNERS), reason="FR-11, promo banners, is not built yet"),
]


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


def picture(name: str = "banner.jpg") -> SimpleUploadedFile:
    content = BytesIO()
    Image.effect_noise((3000, 1200), 64).convert("RGB").save(content, format="JPEG", quality=95)
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/jpeg")


def today() -> date:
    return timezone.localdate()


def banner_model() -> type:
    from apps.store.models import Banner  # noqa: PLC0415

    return Banner


def add(words: str, *, starts: date, ends: date, position: int = 0, **changed: object) -> object:
    values = {"picture": picture(f"{words}.jpg")} | changed
    return banner_model().objects.create(
        words=words, starts=starts, ends=ends, position=position, **values
    )


def get(client: APIClient, address: str = BANNERS) -> list[dict]:
    response = client.get(address)
    assert response.status_code == 200, response.content
    return response.json()


def test_a_banner_with_todays_date_shows_with_its_picture_and_words(
    visitor: APIClient, media_root: Path
) -> None:
    add("Get 5% off your next order", starts=today(), ends=today())

    found = get(visitor)

    assert len(found) == 1
    banner = found[0]
    assert banner["words"] == "Get 5% off your next order"
    address = unquote(urlsplit(banner["picture"]).path)
    assert address.startswith("/media/")
    copy = media_root / address.removeprefix("/media/")
    with Image.open(copy) as small:
        assert max(small.size) <= 1080


@pytest.mark.parametrize(
    "offset_starts,offset_ends",
    [(1, 5), (-5, -1)],
    ids=["still to come", "already past"],
)
def test_a_banner_outside_its_dates_is_hidden(
    visitor: APIClient, offset_starts: int, offset_ends: int
) -> None:
    add(
        "Generated banner",
        starts=today() + timedelta(days=offset_starts),
        ends=today() + timedelta(days=offset_ends),
    )

    assert get(visitor) == []


@pytest.mark.parametrize("edge", ["starts", "ends"], ids=["first day", "last day"])
def test_a_banners_first_and_last_day_are_both_included(visitor: APIClient, edge: str) -> None:
    add(
        "Generated banner",
        starts=today() if edge == "starts" else today() - timedelta(days=3),
        ends=today() if edge == "ends" else today() + timedelta(days=3),
    )

    assert len(get(visitor)) == 1


def test_banners_show_in_the_order_staff_set(visitor: APIClient) -> None:
    add("Third", starts=today(), ends=today(), position=3)
    add("First", starts=today(), ends=today(), position=1)
    add("Second", starts=today(), ends=today(), position=2)

    found = get(visitor)

    assert [banner["words"] for banner in found] == ["First", "Second", "Third"]


def test_only_current_banners_show_among_a_mix(visitor: APIClient) -> None:
    add("Current", starts=today(), ends=today(), position=1)
    add(
        "Still to come",
        starts=today() + timedelta(days=1),
        ends=today() + timedelta(days=5),
        position=2,
    )
    add(
        "Already past",
        starts=today() - timedelta(days=5),
        ends=today() - timedelta(days=1),
        position=3,
    )

    found = get(visitor)

    assert [banner["words"] for banner in found] == ["Current"]


@pytest.mark.parametrize(
    "missing",
    ["picture", "words", "starts", "ends"],
    ids=["no picture", "no words", "no starts", "no ends"],
)
def test_a_banner_needs_a_picture_words_and_both_dates(missing: str) -> None:
    values = {
        "picture": picture(),
        "words": "Generated banner",
        "starts": today(),
        "ends": today(),
    }
    values[missing] = "" if missing in ("words", "picture") else None
    banner = banner_model()(**values)

    with pytest.raises(ValidationError):
        banner.full_clean()


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_visitor_cannot_write_banners_through_the_api(visitor: APIClient, method: str) -> None:
    add("Generated banner", starts=today(), ends=today())

    response = getattr(visitor, method)(BANNERS, {"words": "Changed"}, format="json")

    assert response.status_code in (401, 403, 404, 405), response.content
    assert get(visitor)[0]["words"] == "Generated banner"
