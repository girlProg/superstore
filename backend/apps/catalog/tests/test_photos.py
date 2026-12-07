"""Small copies of product photos, beyond FR-02's acceptance test of their size."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from pytest_django import Settings
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def product_with_photo(content: bytes) -> Product:
    return Product.objects.create(
        name="Cheese puffs",
        size="Big",
        price=Decimal("700.00"),
        category=Category.objects.create(name="Snacks"),
        photo=SimpleUploadedFile("puffs.jpg", content, content_type="image/jpeg"),
    )


# FR-02: "Photos are sent as small copies." A phone's photo records that it is
# turned a quarter (EXIF orientation 6) instead of turning its pixels.
def test_a_phone_photo_stays_the_right_way_up(media_root: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    content = BytesIO()
    Image.new("RGB", (1600, 800), "orange").save(content, format="JPEG", exif=exif)
    puffs = product_with_photo(content.getvalue())

    address = APIClient().get(f"/api/v1/products/{puffs.pk}/").json()["photo"]

    with Image.open(media_root / address.removeprefix("/media/")) as copy:
        assert copy.size == (540, 1080)


# FR-02: customers browse the shelf; one lost file must not stop that.
def test_a_product_whose_photo_file_is_gone_is_still_listed() -> None:
    puffs = product_with_photo(b"not kept")
    Path(puffs.photo.path).unlink()

    response = APIClient().get("/api/v1/products/")

    assert response.status_code == 200
    assert [(item["name"], item["photo"]) for item in response.json()] == [("Cheese puffs", None)]
