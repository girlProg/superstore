"""Shared setup for the role tests, which run from backend/ with the backend's settings.

Run them with `make backend-test`. Run alone, without the backend's settings, pytest
skips these tests silently or fails on import, so the run stops here instead.
"""

import pytest
from django.conf import settings

EXPECTED_SETTINGS = "config.settings.test"


def pytest_sessionstart(session: pytest.Session) -> None:
    if not settings.configured or settings.SETTINGS_MODULE != EXPECTED_SETTINGS:
        pytest.exit(
            f"The role tests need the backend settings ({EXPECTED_SETTINGS}). "
            "Run them with `make backend-test`.",
            returncode=pytest.ExitCode.USAGE_ERROR,
        )
