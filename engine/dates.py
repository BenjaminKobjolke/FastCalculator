"""Pure calendar values and the shared names used by date expressions."""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta

RELATIVE_DATE_NAMES: dict[str, int] = {
    "today": 0,
    "tomorrow": 1,
    "yesterday": -1,
    "heute": 0,
    "morgen": 1,
    "gestern": -1,
}

CALENDAR_UNIT_ALIASES: dict[str, str] = {
    "day": "day",
    "days": "day",
    "tag": "day",
    "tage": "day",
    "tagen": "day",
    "week": "week",
    "weeks": "week",
    "woche": "week",
    "wochen": "week",
    "month": "month",
    "months": "month",
    "monat": "month",
    "monate": "month",
    "monaten": "month",
    "year": "year",
    "years": "year",
    "jahr": "year",
    "jahre": "year",
    "jahren": "year",
}


@dataclass(frozen=True)
class CalendarOffset:
    """An ordered calendar displacement, with month shifts applied before days."""

    months: int = 0
    days: int = 0

    def __post_init__(self) -> None:
        values = (self.months, self.days)
        if any(isinstance(value, bool) or not isinstance(value, int) for value in values):
            raise ValueError("calendar offsets must contain whole integers")

    def __add__(self, other: object) -> CalendarOffset:
        if not isinstance(other, CalendarOffset):
            raise TypeError("calendar offsets can only be added to calendar offsets")
        return CalendarOffset(self.months + other.months, self.days + other.days)

    def __sub__(self, other: object) -> CalendarOffset:
        if not isinstance(other, CalendarOffset):
            raise TypeError("calendar offsets can only be subtracted from calendar offsets")
        return CalendarOffset(self.months - other.months, self.days - other.days)

    def __neg__(self) -> CalendarOffset:
        return CalendarOffset(-self.months, -self.days)


def month_offset(value: float, months_per_unit: int = 1) -> CalendarOffset:
    """Build a whole-month offset, rejecting fractional or non-finite amounts."""
    amount = _whole_integer(value)
    return CalendarOffset(months=amount * months_per_unit)


def day_offset(value: float, days_per_unit: int = 1) -> CalendarOffset:
    """Build an integral calendar-day offset from days or weeks."""
    amount = _whole_integer(value)
    return CalendarOffset(days=amount * days_per_unit)


def _whole_integer(value: float) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("calendar offsets must be numeric")
    if not math.isfinite(value) or value != int(value):
        raise ValueError("calendar offsets must be finite whole numbers")
    return int(value)


def date_difference_days(start: date, end: date) -> int:
    """Return signed elapsed calendar days from ``start`` to ``end``."""
    if isinstance(start, datetime) or isinstance(end, datetime):
        raise ValueError("calendar dates cannot include a time")
    return (end - start).days


def shift_date(value: date, offset: CalendarOffset) -> date | None:
    """Shift by months (clamped) and then days; return None if out of range."""
    if isinstance(value, datetime):
        raise ValueError("calendar dates cannot include a time")
    month_index = value.year * 12 + value.month - 1 + offset.months
    year, month_zero = divmod(month_index, 12)
    if not 1 <= year <= 9999:
        return None
    month = month_zero + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    shifted = date(year, month, day)
    try:
        return shifted + timedelta(days=offset.days)
    except OverflowError:
        return None
