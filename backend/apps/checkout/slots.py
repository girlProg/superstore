"""The one-hour delivery slots a customer may pick at checkout."""

from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.store.models import DAYS, StoreSettings

SLOT_LENGTH = timedelta(hours=1)


class SlotError(Exception):
    """The slot a customer asked for cannot be delivered to."""


def next_full_hour(moment: datetime) -> datetime:
    start_of_hour = moment.replace(minute=0, second=0, microsecond=0)
    return start_of_hour + timedelta(hours=1)


def validate_slot(starts_at: datetime, store: StoreSettings) -> None:
    now = timezone.localtime()
    local_start = timezone.localtime(starts_at)
    if local_start != local_start.replace(minute=0, second=0, microsecond=0):
        message = "A delivery slot starts on the hour."
        raise SlotError(message)
    if local_start < next_full_hour(now):
        message = "This slot has already passed. Choose the next full hour or later."
        raise SlotError(message)
    if local_start.date() not in (now.date(), now.date() + timedelta(days=1)):
        message = "Delivery is today or tomorrow only."
        raise SlotError(message)
    if store.opening_hours is not None:
        day = store.opening_hours[DAYS[local_start.weekday()]]
        opens = _parse(day["opens"])
        closes = _parse(day["closes"])
        slot_ends = local_start + SLOT_LENGTH
        if local_start.time() < opens or slot_ends.time() > closes:
            message = "This slot is outside the store's opening hours."
            raise SlotError(message)


def _parse(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))
