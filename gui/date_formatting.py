"""Localized rendering for calendar result payloads."""

from __future__ import annotations

from datetime import date

from engine.dates import CalendarOffset
from gui.i18n import current_language, t

_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def format_date(value: date) -> str:
    """Format a date with a translated weekday and locale-specific ordering."""
    weekday = t(f"dates.weekdays.{_WEEKDAYS[value.weekday()]}")
    rendered = value.strftime("%d.%m.%Y" if current_language() == "de" else "%Y-%m-%d")
    return f"{weekday}, {rendered}"


def format_calendar_offset(value: CalendarOffset) -> str:
    """Render normalized month and day components, omitting zero components."""
    parts: list[str] = []
    if value.months:
        parts.append(_unit(value.months, "month"))
    if value.days:
        parts.append(_unit(value.days, "day"))
    return ", ".join(parts) or _unit(0, "day")


def format_calendar_days(value: float) -> str:
    """Render an integral calendar-day quantity without inherited decimals."""
    if value.is_integer():
        return _unit(int(value), "day")
    return f"{value:g} {_unit_name('day', False)}"


def _unit(amount: int, name: str) -> str:
    return f"{amount} {_unit_name(name, abs(amount) == 1)}"


def _unit_name(name: str, singular: bool) -> str:
    return t(f"dates.units.{name}_{'one' if singular else 'other'}")
