from datetime import timedelta

import pytest
from django.utils import timezone

from apps.checkout.slots import SlotError, next_full_hour, validate_slot
from apps.store.models import StoreSettings


def test_next_full_hour_rounds_up() -> None:
    now = timezone.now().replace(hour=14, minute=5, second=0, microsecond=0)

    assert next_full_hour(now).hour == 15
    assert next_full_hour(now).minute == 0


def test_next_full_hour_on_the_hour_still_moves_forward() -> None:
    now = timezone.now().replace(hour=14, minute=0, second=0, microsecond=0)

    assert next_full_hour(now) == now + timedelta(hours=1)


@pytest.mark.django_db
def test_a_slot_not_on_the_hour_is_refused() -> None:
    slot = next_full_hour(timezone.localtime()) + timedelta(minutes=30)

    with pytest.raises(SlotError):
        validate_slot(slot, StoreSettings())


@pytest.mark.django_db
def test_a_slot_three_days_away_is_refused() -> None:
    slot = next_full_hour(timezone.localtime()) + timedelta(days=3)

    with pytest.raises(SlotError):
        validate_slot(slot, StoreSettings())


@pytest.mark.django_db
def test_a_slot_outside_opening_hours_is_refused() -> None:
    # A store that is never open: every slot falls outside it, whatever time the test runs.
    store = StoreSettings(
        opening_hours={
            day: {"opens": "00:00", "closes": "00:00"}
            for day in (
                "monday",
                "tuesday",
                "wednesday",
                "thursday",
                "friday",
                "saturday",
                "sunday",
            )
        }
    )
    slot = next_full_hour(timezone.localtime())

    with pytest.raises(SlotError):
        validate_slot(slot, store)


@pytest.mark.django_db
def test_a_slot_with_no_opening_hours_set_is_not_checked_against_them() -> None:
    slot = next_full_hour(timezone.localtime())

    validate_slot(slot, StoreSettings())
