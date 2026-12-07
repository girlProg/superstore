"""Attempts to get bad store settings saved, or past the door.

Intent: FR-10 and FR-09 in board/features.yaml. There is one set of settings, the
header colour is one of three, each day has one open and one close time, the logo
is a picture kept as a small copy, and only staff (active superusers) may change
anything. A refused change must leave every setting as it was.
"""

from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

STORE = "/api/v1/store/"
SESSION = "/api/v1/session/"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
PASSPHRASE = "a-generated-passphrase-91"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def a_superuser() -> User:
    return User.objects.create_superuser(
        "store.manager@example.test", "Generated Manager", PASSPHRASE
    )


def week(opens: str = "07:00", closes: str = "22:00") -> dict[str, object]:
    return {day: {"opens": opens, "closes": closes} for day in DAYS}


def picture(width: int, height: int, file_format: str = "PNG") -> bytes:
    content = BytesIO()
    Image.new("RGB", (width, height), "green").save(content, format=file_format)
    return content.getvalue()


@pytest.fixture
def staff() -> APIClient:
    """Staff, with every setting already filled in."""
    client = APIClient()
    client.force_login(a_superuser())
    # The logo goes first, so a logo upload that wiped other settings would still show.
    logo = SimpleUploadedFile("logo.png", picture(300, 300))
    assert client.patch(STORE, {"logo": logo}, format="multipart").status_code == 200
    response = client.patch(
        STORE,
        {
            "name": "Generated Market",
            "address": "1 Generated Road",
            "look": {"header": "green"},
            "opening_hours": week(),
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    return client


def settings_now() -> dict[str, object]:
    return APIClient().get(STORE).json()


BAD_CHANGES: dict[str, dict[str, object]] = {
    "a colour in capitals": {"look": {"header": "RED"}},
    "a colour by its code": {"look": {"header": "#2A7F43"}},
    "an empty colour": {"look": {"header": ""}},
    "no colour": {"look": {"header": None}},
    "a look that is text": {"look": "red"},
    "a look that is a list": {"look": ["red"]},
    "no look at all": {"look": None},
    "no name at all": {"name": None},
    "a name too long": {"name": "n" * 101},
    "an address too long": {"address": "a" * 256},
    "a null character in the name": {"name": "Generated\x00Market"},
    "hour 25": {"opening_hours": week("07:00", "25:00")},
    "minute 60": {"opening_hours": week("07:60", "22:00")},
    "a time in words": {"opening_hours": week("seven", "22:00")},
    "an empty time": {"opening_hours": week("", "22:00")},
    "a missing time": {"opening_hours": week() | {"sunday": {"opens": "07:00", "closes": None}}},
    "a day that is nothing": {"opening_hours": week() | {"sunday": None}},
    "six days": {"opening_hours": {day: week()[day] for day in DAYS[:-1]}},
    "an empty week": {"opening_hours": {}},
    "a week that is text": {"opening_hours": "always"},
    "a week that is a list": {"opening_hours": [week()]},
    "a logo that is text": {"logo": "logo.png"},
}


@pytest.mark.parametrize("change", BAD_CHANGES.values(), ids=BAD_CHANGES.keys())
def test_a_bad_value_is_refused_and_nothing_else_in_the_change_is_saved(
    staff: APIClient, change: dict[str, object]
) -> None:
    before = settings_now()
    # A good value travels with the bad one, and must not be saved either.
    other = "address" if "name" in change else "name"

    response = staff.patch(STORE, {other: "Saved by mistake"} | change, format="json")

    assert response.status_code == 400, response.content
    assert settings_now() == before


@pytest.mark.parametrize("body", ["{", "[]", '"red"', "null"])
def test_a_body_that_is_not_a_set_of_changes_is_refused(staff: APIClient, body: str) -> None:
    before = settings_now()

    response = staff.patch(STORE, body, content_type="application/json")

    assert response.status_code == 400, response.content
    assert settings_now() == before


def test_the_longest_name_and_address_are_kept_whole(staff: APIClient) -> None:
    change = {"name": "n" * 100, "address": "a" * 255}

    assert staff.patch(STORE, change, format="json").status_code == 200

    store = settings_now()
    assert (store["name"], store["address"]) == ("n" * 100, "a" * 255)


def test_changing_one_setting_keeps_all_the_others(staff: APIClient) -> None:
    before = settings_now()

    assert staff.patch(STORE, {"address": "2 Generated Road"}, format="json").status_code == 200

    assert settings_now() == before | {"address": "2 Generated Road"}


def test_a_logo_sent_on_its_own_keeps_all_the_other_settings(staff: APIClient) -> None:
    before = settings_now()
    logo = SimpleUploadedFile("new.png", picture(200, 200))

    assert staff.patch(STORE, {"logo": logo}, format="multipart").status_code == 200

    after = settings_now()
    assert after["logo"] != before["logo"]
    assert after | {"logo": None} == before | {"logo": None}


def test_the_first_and_last_minutes_of_a_day_are_kept(staff: APIClient) -> None:
    change = {"opening_hours": week("00:00", "23:59")}

    assert staff.patch(STORE, change, format="json").status_code == 200

    assert settings_now()["opening_hours"] == week("00:00", "23:59")


NOT_PICTURES = {
    "text named as a picture": ("logo.png", b"not an image"),
    "an empty file": ("logo.png", b""),
    "a drawing that runs a script": (
        "logo.svg",
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
    ),
    "a web page": ("logo.html", b"<html><script>alert(1)</script></html>"),
    "a picture cut off in its header": ("logo.png", picture(64, 64)[:20]),
    "a picture named as a web page": ("logo.html", picture(64, 64)),
}


@pytest.mark.parametrize(("filename", "content"), NOT_PICTURES.values(), ids=NOT_PICTURES.keys())
def test_a_logo_that_is_not_a_picture_is_refused_and_the_old_one_stays(
    staff: APIClient, media_root: Path, filename: str, content: bytes
) -> None:
    before = settings_now()
    files = sorted(media_root.rglob("*"))

    response = staff.patch(
        STORE,
        {"logo": SimpleUploadedFile(filename, content, content_type="image/png")},
        format="multipart",
    )

    assert response.status_code == 400, response.content
    assert settings_now() == before
    assert sorted(media_root.rglob("*")) == files


# The file's name is the uploader's to choose; what is served must not follow it.
@pytest.mark.parametrize("filename", ["../../logo.png", "..\\logo.png", "l" * 300 + ".png"])
def test_a_logo_is_kept_in_the_store_folder_whatever_the_file_is_called(
    staff: APIClient, media_root: Path, filename: str
) -> None:
    response = staff.patch(
        STORE,
        {"logo": SimpleUploadedFile(filename, picture(300, 300))},
        format="multipart",
    )

    assert response.status_code == 200, response.content
    address = settings_now()["logo"]
    assert address.startswith("/media/store/")
    assert address.endswith(".webp")
    with Image.open(media_root / address.removeprefix("/media/")) as saved:
        assert saved.format == "WEBP"


@pytest.mark.parametrize(("width", "height"), [(4000, 100), (100, 4000), (1, 1)])
def test_a_logo_of_an_odd_shape_is_kept_small(
    staff: APIClient, media_root: Path, width: int, height: int
) -> None:
    logo = SimpleUploadedFile("logo.png", picture(width, height))

    assert staff.patch(STORE, {"logo": logo}, format="multipart").status_code == 200

    address = settings_now()["logo"]
    with Image.open(media_root / address.removeprefix("/media/")) as saved:
        assert 1 <= max(saved.size) <= 1080


def a_customer() -> User:
    return User.objects.create_user("customer@example.test", "Generated Customer", PASSPHRASE)


def sign_in_nobody(client: APIClient) -> None:
    client.logout()


def sign_in_a_customer(client: APIClient) -> None:
    client.force_login(a_customer())


def sign_in_staff_then_deactivate(client: APIClient) -> None:
    client.force_login(User.objects.get(is_superuser=True))
    User.objects.filter(is_superuser=True).update(is_active=False)


def sign_in_staff_then_remove_the_right(client: APIClient) -> None:
    client.force_login(User.objects.get(is_superuser=True))
    User.objects.filter(is_superuser=True).update(is_superuser=False)


OUTSIDERS = [
    sign_in_nobody,
    sign_in_a_customer,
    sign_in_staff_then_deactivate,
    sign_in_staff_then_remove_the_right,
]


@pytest.mark.parametrize("sign_in", OUTSIDERS)
def test_only_an_active_superuser_can_change_the_settings_or_is_called_staff(
    staff: APIClient, sign_in: Callable[[APIClient], None]
) -> None:
    before = settings_now()
    outsider = APIClient()
    sign_in(outsider)

    attempts = [
        outsider.patch(STORE, {"name": "Changed"}, format="json"),
        outsider.patch(STORE, {"logo": None}, format="json"),
        outsider.patch(
            STORE,
            {"logo": SimpleUploadedFile("logo.png", picture(30, 30))},
            format="multipart",
        ),
    ]

    assert [response.status_code for response in attempts] == [403, 403, 403]
    assert outsider.get(SESSION).json()["is_staff"] is False
    assert settings_now() == before


@pytest.mark.parametrize("method", ["put", "post", "delete"])
@pytest.mark.parametrize("who", ["staff", "visitor"])
def test_nobody_replaces_adds_or_deletes_the_settings(
    staff: APIClient, method: str, who: str
) -> None:
    before = settings_now()
    client = staff if who == "staff" else APIClient()

    response = getattr(client, method)(STORE, {"name": "Another store"}, format="json")

    assert response.status_code in (403, 405), response.content
    assert settings_now() == before


# A page on another site can make a staff browser post a form, but never read the token.
@pytest.mark.parametrize("token", [None, "", "a" * 64], ids=["none", "empty", "made up"])
def test_a_staff_browser_cannot_be_made_to_save_without_its_own_token(
    staff: APIClient, token: str | None
) -> None:
    before = settings_now()
    browser = APIClient(enforce_csrf_checks=True)
    browser.force_login(User.objects.get(is_superuser=True))
    browser.get(SESSION)

    response = browser.patch(
        STORE,
        {"name": "Changed from elsewhere"},
        format="multipart",
        headers={} if token is None else {"X-CSRFToken": token},
    )

    assert response.status_code == 403, response.content
    assert settings_now() == before


def test_signing_in_always_comes_back_to_the_dashboard(client: APIClient) -> None:
    response = client.get("/api/v1/sign-in/", {"next": "https://elsewhere.example/"})

    assert response.status_code == 302
    assert response["Location"].endswith("?next=/dashboard")
    assert "elsewhere" not in response["Location"]
