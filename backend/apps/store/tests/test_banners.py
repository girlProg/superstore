"""FR-11: promo banners on the home screen."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory
from apps.store.models import Banner

pytestmark = pytest.mark.django_db

BANNERS = "/api/v1/banners/"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(SuperuserFactory.create())
    return client


def a_photo(name: str = "banner.png") -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (1600, 800), "orange").save(content, "PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def days(offset: int) -> str:
    return (timezone.localdate() + timedelta(days=offset)).isoformat()


def a_banner(**fields: object) -> Banner:
    values: dict[str, object] = {
        "picture": a_photo(),
        "words": "Half off cheese puffs",
        "starts": timezone.localdate() - timedelta(days=1),
        "ends": timezone.localdate() + timedelta(days=1),
        **fields,
    }
    return Banner.objects.create(**values)


def test_a_banner_whose_dates_are_current_shows_to_anyone() -> None:
    a_banner(words="Current deal")

    response = APIClient().get(BANNERS)

    assert response.status_code == 200, response.content
    assert [each["words"] for each in response.json()] == ["Current deal"]


@pytest.mark.parametrize(
    ("starts", "ends"), [(1, 10), (-10, -1)], ids=["still to come", "already past"]
)
def test_a_banner_outside_its_dates_is_hidden_from_a_customer(starts: int, ends: int) -> None:
    a_banner(starts=days(starts), ends=days(ends))

    response = APIClient().get(BANNERS)

    assert response.json() == []


def test_banners_show_in_the_order_staff_set() -> None:
    a_banner(words="Second", position=2)
    a_banner(words="First", position=1)

    response = APIClient().get(BANNERS)

    assert [each["words"] for each in response.json()] == ["First", "Second"]


def test_staff_see_every_banner_current_or_not(staff: APIClient) -> None:
    a_banner(words="Past", starts=days(-10), ends=days(-1))
    a_banner(words="Current")
    a_banner(words="Future", starts=days(1), ends=days(10))

    response = staff.get(BANNERS)

    assert {each["words"] for each in response.json()} == {"Past", "Current", "Future"}


def test_a_customer_cannot_add_a_banner() -> None:
    response = APIClient().post(
        BANNERS,
        {"picture": a_photo(), "words": "Deal", "starts": days(0), "ends": days(1)},
        format="multipart",
    )

    assert response.status_code in (401, 403)


def test_staff_add_a_banner_with_a_photo(staff: APIClient, media_root: Path) -> None:
    response = staff.post(
        BANNERS,
        {
            "picture": a_photo(),
            "words": "Half off cheese puffs",
            "starts": days(0),
            "ends": days(1),
        },
        format="multipart",
    )

    assert response.status_code == 201, response.content
    banner = Banner.objects.get()
    assert banner.words == "Half off cheese puffs"
    assert banner.picture.name == "banners/banner.png"
    assert (media_root / "banners" / "banner.png").is_file()


def test_an_end_date_before_the_start_date_is_refused(staff: APIClient) -> None:
    response = staff.post(
        BANNERS,
        {"picture": a_photo(), "words": "Deal", "starts": days(1), "ends": days(0)},
        format="multipart",
    )

    assert response.status_code == 400
    assert "ends" in response.json()
    assert not Banner.objects.exists()


def test_staff_change_a_banners_words_and_position(staff: APIClient) -> None:
    banner = a_banner(position=1)

    response = staff.patch(
        f"{BANNERS}{banner.pk}/", {"words": "New words", "position": 5}, format="json"
    )

    assert response.status_code == 200, response.content
    banner.refresh_from_db()
    assert (banner.words, banner.position) == ("New words", 5)


def test_staff_delete_a_banner(staff: APIClient) -> None:
    banner = a_banner()

    response = staff.delete(f"{BANNERS}{banner.pk}/")

    assert response.status_code == 204
    assert not Banner.objects.exists()


def test_a_customer_cannot_delete_a_banner() -> None:
    banner = a_banner()

    response = APIClient().delete(f"{BANNERS}{banner.pk}/")

    assert response.status_code in (401, 403)
    assert Banner.objects.exists()


def test_a_banner_photo_is_sent_as_a_small_copy(media_root: Path) -> None:
    banner = a_banner()

    address = APIClient().get(BANNERS).json()[0]["picture"]

    with Image.open(media_root / address.removeprefix("/media/")) as copy:
        assert max(copy.size) == 960
    assert banner.picture.name == "banners/banner.png"
