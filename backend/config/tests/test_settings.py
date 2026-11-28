import re

from django.apps import apps
from django.conf import settings
from django.contrib.auth.hashers import Argon2PasswordHasher
from django.db import models

from config.settings import base
from config.wsgi import application


def test_passwords_are_hashed_with_argon2_outside_tests() -> None:
    assert base.PASSWORD_HASHERS == ["django.contrib.auth.hashers.Argon2PasswordHasher"]


def test_argon2_is_installed() -> None:
    hasher = Argon2PasswordHasher()

    assert hasher.encode("a-long-passphrase", hasher.salt()).startswith("argon2$")


def test_times_are_kept_with_a_zone_and_shown_in_nigerian_time() -> None:
    assert settings.USE_TZ
    assert settings.TIME_ZONE == "Africa/Lagos"


def test_every_request_is_one_database_transaction() -> None:
    assert settings.DATABASES["default"]["ATOMIC_REQUESTS"] is True


def test_every_model_of_ours_has_a_uuid_id() -> None:
    ours = [model for model in apps.get_models() if model.__module__.startswith("apps.")]

    assert ours
    assert all(isinstance(model._meta.pk, models.UUIDField) for model in ours)


def test_the_example_lists_every_setting_the_backend_reads() -> None:
    settings_files = (base.BASE_DIR / "config" / "settings").glob("*.py")
    read = {
        name
        for file in settings_files
        for name in re.findall(r'env\.\w+\(\s*"([A-Z_]+)"', file.read_text())
    }
    example = (base.BASE_DIR / ".env.example").read_text().splitlines()
    listed = {line.split("=", 1)[0] for line in example if line and not line.startswith("#")}

    assert read
    assert listed == read


def test_the_web_server_entry_point_loads() -> None:
    assert callable(application)
