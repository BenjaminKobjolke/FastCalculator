"""Protect marked dates and rewrite calendar words into safe numeric calls."""

from __future__ import annotations

import re
from datetime import date

from .dates import CALENDAR_UNIT_ALIASES, RELATIVE_DATE_NAMES

_DATE = re.compile(r"@(?:(\d{4})-(\d{2})-(\d{2})|(\d{2})\.(\d{2})\.(\d{4}))")
_BAD_DATE = re.compile(r"@(\S+)")
_WORD = re.compile(r"\b(today|tomorrow|yesterday|heute|morgen|gestern)\b", re.I)
_OFFSET = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s+(day|days|tag|tage|tagen|week|weeks|woche|wochen|month|months|monat|monate|monaten|year|years|jahr|jahre|jahren)\b", re.I)


def rewrite_dates(expr: str) -> str:
    """Rewrite only explicitly marked literals; malformed markers remain invalid."""
    protected: list[str] = []

    def protect(match: re.Match[str]) -> str:
        parts = match.groups()
        if parts[0] is not None:
            year, month, day = map(int, parts[:3])
        else:
            day, month, year = map(int, parts[3:])
        try:
            date(year, month, day)
        except ValueError:
            protected.append("_")
        else:
            protected.append(f"_date_{year}_{month:02}_{day:02}")
        return f"_date_token_{len(protected)-1}_"

    expr = _DATE.sub(protect, expr)
    # Any @ not consumed as a valid complete token is left to fail parsing.
    expr = _BAD_DATE.sub(lambda m: "_invalid_date_token", expr)
    expr = _WORD.sub(lambda m: f"_relative({RELATIVE_DATE_NAMES[m.group(0).lower()]})", expr)

    def offset(match: re.Match[str]) -> str:
        unit = CALENDAR_UNIT_ALIASES[match.group(2).lower()]
        if unit in {"day", "week"}:
            return match.group(0)
        scale = {"day": 1, "week": 7, "month": 1, "year": 12}[unit]
        constructor = "_calendar_month" if unit in {"month", "year"} else "_calendar_day"
        return f"{constructor}({match.group(1)},{scale})"

    expr = _OFFSET.sub(offset, expr)
    for index, value in enumerate(protected):
        expr = expr.replace(f"_date_token_{index}_", value)
    return expr
