"""The FR-01 notes in board/features.yaml: photos are served only when DEBUG is on."""

import importlib
from collections.abc import Iterator
from pathlib import Path

import pytest
from django.test import Client
from django.urls import clear_url_caches
from pytest_django import Settings

import config.urls

# Every request opens a transaction (ATOMIC_REQUESTS), so serving a file needs the database.
pytestmark = pytest.mark.django_db


def reload_urls() -> None:
    """The routes are chosen when the module is imported, so a new DEBUG needs a new import."""
    importlib.reload(config.urls)
    clear_url_caches()


@pytest.fixture
def photo(settings: Settings, tmp_path: Path) -> Iterator[str]:
    settings.MEDIA_ROOT = tmp_path
    (tmp_path / "products").mkdir()
    (tmp_path / "products" / "salt.png").write_bytes(b"photo bytes")
    yield "/media/products/salt.png"
    settings.DEBUG = False
    reload_urls()


@pytest.mark.parametrize(("debug", "status"), [(True, 200), (False, 404)])
def test_a_photo_is_served_only_while_debug_is_on(
    client: Client, settings: Settings, photo: str, *, debug: bool, status: int
) -> None:
    settings.DEBUG = debug
    reload_urls()

    assert client.get(photo).status_code == status
