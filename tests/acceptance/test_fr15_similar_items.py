"""Acceptance tests for ticket FR-15, similar items on the product page, in board/features.yaml.

How many products the product page's row shows is a store setting. The build adds it to
/api/v1/store/, which test_fr10_store_settings.py describes, as the one whole number in
that address's answer. Visitors read it there and only staff change it, with PATCH.

The ticket fixes no name for the setting, so these tests find it as that one whole
number. They are skipped until /api/v1/store/ answers with a whole number.
"""

from typing import TYPE_CHECKING

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings

STORE = "/api/v1/store/"


pytestmark = pytest.mark.django_db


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


def whole_numbers(data: object, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], int]:
    if isinstance(data, dict):
        return {
            found: number
            for key, value in data.items()
            for found, number in whole_numbers(value, (*path, key)).items()
        }
    # A bool is an int to Python, but not a number to the store.
    if isinstance(data, int) and not isinstance(data, bool):
        return {path: data}
    return {}


def value_at(data: dict, path: tuple[str, ...]) -> object:
    for key in path:
        data = data[key]
    return data


def change_at(path: tuple[str, ...], value: object) -> dict:
    change: object = value
    for key in reversed(path):
        change = {key: change}
    assert isinstance(change, dict)
    return change


@pytest.fixture
def how_many(visitor: APIClient) -> tuple[str, ...]:
    """Where in the store settings the setting for how many products show sits."""
    numbers = whole_numbers(read(visitor))
    if not numbers:
        pytest.skip("FR-15, similar items on the product page, is not built yet")
    assert len(numbers) == 1, f"FR-10 has no whole-number setting, so FR-15 adds one: {numbers}"
    return next(iter(numbers))


def test_the_store_shows_8_products_in_the_row_before_staff_change_anything(
    visitor: APIClient, how_many: tuple[str, ...]
) -> None:
    assert value_at(read(visitor), how_many) == 8


def test_how_many_staff_set_is_what_a_visitor_reads(
    staff: APIClient, visitor: APIClient, how_many: tuple[str, ...]
) -> None:
    assert staff.patch(STORE, {"name": "Generated Market"}, format="json").status_code == 200

    for count in (3, 12):
        changed = staff.patch(STORE, change_at(how_many, count), format="json")
        assert changed.status_code == 200, changed.content
        store = read(visitor)
        assert value_at(store, how_many) == count
        assert store["name"] == "Generated Market"


@pytest.mark.parametrize("signed_in", [False, True], ids=["visitor", "customer"])
def test_only_staff_may_change_how_many_show(
    visitor: APIClient, how_many: tuple[str, ...], *, signed_in: bool
) -> None:
    outsider = APIClient()
    if signed_in:
        outsider.force_login(
            User.objects.create_user(
                "customer@example.test", "Generated Customer", "a-generated-passphrase-91"
            )
        )

    response = outsider.patch(STORE, change_at(how_many, 2), format="json")

    assert response.status_code in (401, 403), response.content
    assert value_at(read(visitor), how_many) == 8
