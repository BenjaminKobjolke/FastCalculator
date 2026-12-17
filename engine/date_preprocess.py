"""Protect marked dates and rewrite calendar words into safe numeric calls."""

from __future__ import annotations

import re
from datetime import date

from .dates import CALENDAR_UNIT_ALIASES, RELATIVE_DATE_NAMES

_DATE = re.compile(
    r"@(?:(\d{4})-(\d{2})-(\d{2})|(\d{2})\.(\d{2})\.(\d{4}))(?![\w.])"
)
_BAD_DATE = re.compile(r"@\S*")
_WORD = re.compile(r"\b(today|tomorrow|yesterday|heute|morgen|gestern)\b", re.I)
_OFFSET = re.compile(
    rf"(?<![\w.])(\d+(?:[.,]\d+)?)\s+({'|'.join(CALENDAR_UNIT_ALIASES)})\b", re.I
)


def rewrite_dates(expr: str, protected: dict[str, str]) -> str:
    """Protect marked dates until numeric punctuation and unknown words are handled."""
    source = expr

    def protect(match: re.Match[str]) -> str:
        parts = match.groups()
        if parts[0] is not None:
            year, month, day = map(int, parts[:3])
        else:
            day, month, year = map(int, parts[3:])
        try:
            date(year, month, day)
        except ValueError:
            replacement = "_invalid_date()"
        else:
            replacement = f"_date({year},{month},{day})"
        return _protect_token(source, protected, replacement)

    expr = _DATE.sub(protect, expr)
    expr = _BAD_DATE.sub(
        lambda match: _protect_token(source, protected, "_invalid_date()"), expr
    )
    expr = _WORD.sub(lambda m: f"_relative({RELATIVE_DATE_NAMES[m.group(0).lower()]})", expr)

    def offset(match: re.Match[str]) -> str:
        unit = CALENDAR_UNIT_ALIASES[match.group(2).lower()]
        if unit in {"day", "week"}:
            return match.group(0)
        scale = {"day": 1, "week": 7, "month": 1, "year": 12}[unit]
        constructor = "_calendar_month" if unit in {"month", "year"} else "_calendar_day"
        return f"{constructor}({match.group(1)};{scale})"

    expr = _OFFSET.sub(offset, expr)
    return expr


def _protect_token(source: str, protected: dict[str, str], value: str) -> str:
    """Use a per-expression identifier that cannot collide with user input."""
    index = len(protected)
    token = f"_fc_date_literal_{index}_"
    while token in source or token in protected:
        index += 1
        token = f"_fc_date_literal_{index}_"
    protected[token] = value
    return token


def restore_date_tokens(expr: str, protected: dict[str, str]) -> str:
    """Restore generated constructors after all punctuation-sensitive passes."""
    for token, value in protected.items():
        expr = expr.replace(token, value)
    return expr
