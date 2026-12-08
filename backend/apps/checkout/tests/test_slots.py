from datetime import date, time

from django.utils import timezone

from apps.checkout.slots import available_slots, is_offered, next_full_hour
from apps.store.models import StoreSettings

HOURS = {"opens": "08:00", "closes": "20:00"}
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
OPEN_EVERY_DAY = dict.fromkeys(DAYS, HOURS)


def test_next_full_hour_rounds_up() -> None:
    now = timezone.now().replace(hour=14, minute=5, second=0, microsecond=0)

    assert next_full_hour(now).hour == 15


def test_next_full_hour_on_the_hour_still_moves_forward() -> None:
    now = timezone.now().replace(hour=14, minute=0, second=0, microsecond=0)

    assert next_full_hour(now).hour == 15


def test_no_slots_before_the_store_sets_its_hours() -> None:
    assert available_slots(StoreSettings()) == []


def test_slots_are_sorted_earliest_first() -> None:
    store = StoreSettings(opening_hours=OPEN_EVERY_DAY)

    slots = available_slots(store)

    assert slots == sorted(slots, key=lambda slot: (slot.date, slot.start))
    assert all(slot.end.hour == slot.start.hour + 1 for slot in slots)


def test_an_unoffered_slot_is_not_offered() -> None:
    store = StoreSettings(opening_hours=OPEN_EVERY_DAY)

    assert is_offered(date=date(2099, 1, 1), start=time(10, 0), store=store) is False
