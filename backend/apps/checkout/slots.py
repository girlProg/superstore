"""The one-hour delivery slots a customer may pick at checkout.

GET /api/v1/delivery-slots/ and the checkout endpoint both read the same list, so a
slot the checkout endpoint refuses is never one the shop itself offered.
"""

from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.store.models import DAYS, StoreSettings

DAYS_AHEAD = (0, 1)  # today and tomorrow


@dataclass(frozen=True, slots=True)
class Slot:
    date: date_type
    start: time
    end: time

    def as_dict(self) -> dict[str, str]:
        return {
            "date": self.date.isoformat(),
            "start": self.start.strftime("%H:%M"),
            "end": self.end.strftime("%H:%M"),
        }


def next_full_hour(moment: datetime) -> datetime:
    start_of_hour = moment.replace(minute=0, second=0, microsecond=0)
    return start_of_hour + timedelta(hours=1)


def available_slots(store: StoreSettings, *, now: datetime | None = None) -> list[Slot]:
    if store.opening_hours is None:
        return []
    moment = now or timezone.localtime()
    earliest = next_full_hour(moment)
    slots = []
    for days_ahead in DAYS_AHEAD:
        day = (moment + timedelta(days=days_ahead)).date()
        hours = store.opening_hours[DAYS[day.weekday()]]
        opens = _parse(hours["opens"])
        closes = _parse(hours["closes"])
        for hour in range(opens.hour, closes.hour):
            start = time(hour=hour)
            start_at = datetime.combine(day, start, tzinfo=moment.tzinfo)
            if start_at >= earliest:
                slots.append(Slot(date=day, start=start, end=time(hour=hour + 1)))
    return sorted(slots, key=lambda slot: (slot.date, slot.start))


def is_offered(*, date: date_type, start: time, store: StoreSettings) -> bool:
    return any(slot.date == date and slot.start == start for slot in available_slots(store))


def _parse(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))
