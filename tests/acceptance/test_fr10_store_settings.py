"""Acceptance tests for ticket FR-10, store settings, in board/features.yaml.

The build provides one address, /api/v1/store/:

- GET, open to anyone, answers
  {"name": str, "address": str, "logo": media address or null,
   "look": {"header": "red" | "green" | "white"},
   "opening_hours": {"monday" ... "sunday": {"opens": "HH:MM", "closes": "HH:MM"}}}
- PATCH, open to staff only, changes any of these. The logo is sent as multipart.

These tests are skipped until the build adds the `apps.store` app or that address.
"""

from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import Resolver404, resolve
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import User

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

STORE = "/api/v1/store/"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def is_built() -> bool:
    if apps.is_installed("apps.store"):
        return True
    try:
        resolve(STORE)
    except Resolver404:
        return False
    return True


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not is_built(), reason="FR-10, store settings, is not built yet"),
]


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(
        User.objects.create_superuser(
            "store.manager@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    return client


def read(client: APIClient) -> dict:
    response = client.get(STORE)
    assert response.status_code == 200, response.content
    return response.json()


def hours(opens: str, closes: str) -> dict[str, dict[str, str]]:
    return {day: {"opens": opens, "closes": closes} for day in DAYS}


def to_the_minute(opening_hours: dict) -> dict[str, dict[str, str]]:
    return {
        day: {end: time[:5] for end, time in times.items()} for day, times in opening_hours.items()
    }


def test_a_visitor_reads_a_red_header_and_no_logo_before_staff_change_anything(
    visitor: APIClient,
) -> None:
    store = read(visitor)

    assert store["look"] == {"header": "red"}
    assert store["logo"] is None


def test_what_staff_set_is_what_a_visitor_reads(staff: APIClient, visitor: APIClient) -> None:
    week = hours("07:00", "22:00") | {"sunday": {"opens": "09:30", "closes": "18:00"}}

    changed = staff.patch(
        STORE,
        {
            "name": "Generated Market",
            "address": "1 Generated Road",
            "look": {"header": "green"},
            "opening_hours": week,
        },
        format="json",
    )

    assert changed.status_code == 200, changed.content
    store = read(visitor)
    assert store["name"] == "Generated Market"
    assert store["address"] == "1 Generated Road"
    assert store["look"] == {"header": "green"}
    assert to_the_minute(store["opening_hours"]) == week


def test_a_later_change_replaces_the_earlier_one(staff: APIClient, visitor: APIClient) -> None:
    first = {"name": "Generated Market", "look": {"header": "green"}}
    second = {"name": "Second Generated Market", "look": {"header": "white"}}

    for change in (first, second):
        response = staff.patch(STORE, change, format="json")
        assert response.status_code == 200, response.content

    store = read(visitor)
    assert (store["name"], store["look"]) == ("Second Generated Market", {"header": "white"})


def test_a_header_colour_outside_the_three_choices_is_refused(staff: APIClient) -> None:
    response = staff.patch(STORE, {"look": {"header": "blue"}}, format="json")

    assert response.status_code == 400, response.content
    assert read(staff)["look"] == {"header": "red"}


@pytest.mark.parametrize("signed_in", [False, True], ids=["visitor", "customer"])
def test_only_staff_may_change_the_settings(
    staff: APIClient, visitor: APIClient, *, signed_in: bool
) -> None:
    assert staff.patch(STORE, {"name": "Generated Market"}, format="json").status_code == 200
    outsider = APIClient()
    if signed_in:
        outsider.force_login(
            User.objects.create_user(
                "customer@example.test", "Generated Customer", "a-generated-passphrase-91"
            )
        )

    response = outsider.patch(
        STORE, {"name": "Changed by an outsider", "look": {"header": "white"}}, format="json"
    )

    assert response.status_code in (401, 403), response.content
    store = read(visitor)
    assert (store["name"], store["look"]) == ("Generated Market", {"header": "red"})


@pytest.mark.parametrize("method", ["delete", "post"])
def test_there_is_one_set_of_settings_and_it_is_never_deleted_or_added_to(
    staff: APIClient, method: str
) -> None:
    assert staff.patch(STORE, {"name": "Generated Market"}, format="json").status_code == 200

    response = getattr(staff, method)(STORE, {"name": "Another store"}, format="json")

    assert response.status_code == 405, response.content
    assert read(staff)["name"] == "Generated Market"


def test_the_logo_is_saved_as_a_small_copy(
    staff: APIClient, visitor: APIClient, media_root: Path
) -> None:
    original = BytesIO()
    Image.new("RGB", (3000, 3000), "green").save(original, format="PNG")

    response = staff.patch(
        STORE,
        {"logo": SimpleUploadedFile("logo.png", original.getvalue(), content_type="image/png")},
        format="multipart",
    )

    assert response.status_code == 200, response.content
    address = unquote(urlsplit(read(visitor)["logo"]).path)
    assert address.startswith("/media/")
    with Image.open(media_root / address.removeprefix("/media/")) as saved:
        # Three device pixels for each of the 360 a phone screen is wide.
        assert max(saved.size) <= 1080
