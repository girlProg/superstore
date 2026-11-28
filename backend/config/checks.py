from django.conf import settings
from django.core import checks

GUESSABLE_ADMIN_PATHS = frozenset({"/", "admin/"})


def admin_path_is_not_the_default(**_kwargs: object) -> list[checks.CheckMessage]:
    if settings.ADMIN_PATH in GUESSABLE_ADMIN_PATHS:
        return [
            checks.Error(
                "DJANGO_ADMIN_PATH is empty or is Django's default.",
                hint="Set it to an address of your own.",
                id="superstore.E001",
            )
        ]
    return []
