"""What FR-10's acceptance tests leave open about the store settings address."""

from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory
from apps.store.models import DAYS

pytestmark = pytest.mark.django_db

STORE = "/api/v1/store/"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(SuperuserFactory.create())
    return client


def logo_file(content: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile("logo.png", content, content_type="image/png")


def picture(file_format: str) -> bytes:
    content = BytesIO()
    Image.new("RGB", (600, 200), "green").save(content, format=file_format)
    return content.getvalue()


# FR-10: "Opening hours: one open time and one close time for each day of the week."
@pytest.mark.parametrize(
    "week",
    [
        {"monday": {"opens": "07:00", "closes": "22:00"}},
        {day: {"opens": "07:00"} for day in DAYS},
    ],
    ids=["one day only", "no closing times"],
)
def test_a_week_with_gaps_is_refused(staff: APIClient, week: dict[str, object]) -> None:
    response = staff.patch(STORE, {"opening_hours": week}, format="json")

    assert response.status_code == 400
    assert staff.get(STORE).json()["opening_hours"] is None


# FR-10: "The logo is a picture ... It may be empty; then the store's name shows in text."
def test_staff_can_take_the_logo_away(staff: APIClient) -> None:
    staff.patch(STORE, {"logo": logo_file(picture("PNG"))}, format="multipart")
    assert staff.get(STORE).json()["logo"].startswith("/media/store/")

    response = staff.patch(STORE, {"logo": None}, format="json")

    assert response.status_code == 200, response.content
    assert staff.get(STORE).json()["logo"] is None


# FR-10: the logo is a picture; a damaged file must not replace it.
# This one is cut inside its pixel data, so its header still reads as a picture.
def test_a_cut_off_picture_is_refused_as_a_logo(staff: APIClient) -> None:
    whole = picture("JPEG")
    cut = SimpleUploadedFile("logo.jpg", whole[: len(whole) // 2], content_type="image/jpeg")

    response = staff.patch(STORE, {"logo": cut}, format="multipart")

    assert response.status_code == 400
    assert staff.get(STORE).json()["logo"] is None


# FR-09: "Reads and saves go through the backend API. Only staff may change anything."
# A signed-in browser must prove the save came from the shop's own page.
def test_a_signed_in_save_needs_the_token_the_session_address_gives() -> None:
    browser = APIClient(enforce_csrf_checks=True)
    browser.force_login(SuperuserFactory.create())

    refused = browser.patch(STORE, {"name": "Generated Market"}, format="json")
    token = browser.get("/api/v1/session/").json()["csrf_token"]
    saved = browser.patch(
        STORE, {"name": "Generated Market"}, format="json", headers={"X-CSRFToken": token}
    )

    assert (refused.status_code, saved.status_code) == (403, 200)
