import pytest
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from pytest_django import Settings

from config.checks import admin_path_is_not_the_default


@pytest.mark.parametrize("path", ["/", "admin/"])
def test_a_guessable_admin_address_fails_the_check(settings: Settings, path: str) -> None:
    settings.ADMIN_PATH = path

    assert [message.id for message in admin_path_is_not_the_default()] == ["superstore.E001"]


def test_an_address_of_our_own_passes(settings: Settings) -> None:
    settings.ADMIN_PATH = "control-room/"

    assert admin_path_is_not_the_default() == []


def test_django_refuses_to_start_with_a_guessable_admin_address(settings: Settings) -> None:
    settings.ADMIN_PATH = "admin/"

    with pytest.raises(SystemCheckError, match=r"superstore\.E001"):
        call_command("check")
