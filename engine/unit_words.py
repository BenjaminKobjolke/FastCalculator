"""Surface words for units and their conversion targets.

The maps are shared data for preprocessing; unit values and dimensions live in
``units.py``.
"""

from __future__ import annotations

from .dates import CALENDAR_UNIT_ALIASES

_DAY_WEEK_ALIASES = {
    word: unit for word, unit in CALENDAR_UNIT_ALIASES.items() if unit in {"day", "week"}
}

UNIT_ALIASES: dict[str, str] = {
    **_DAY_WEEK_ALIASES,
    "km/h": "kmh",
    "m/s": "_speed_m_s",
    "km/s": "_speed_km_s",
    "kmh": "kmh",
    "kph": "kmh",
    "mph": "mph",
    "km": "km",
    "cm": "cm",
    "centimeter": "cm",
    "centimeters": "cm",
    "centimetre": "cm",
    "centimetres": "cm",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "millimetre": "mm",
    "millimetres": "mm",
    "inch": "inch",
    "inches": "inch",
    "ft": "ft",
    "foot": "ft",
    "feet": "ft",
    "kms": "km",
    "kilometer": "km",
    "kilometers": "km",
    "kilometre": "km",
    "kilometres": "km",
    "mi": "mi",
    "mile": "mi",
    "miles": "mi",
    "m": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "min": "min",
    "h": "h",
    "s": "s",
}

_TIME_UNITS = {"min", "h", "s"}
CONV_TARGETS: dict[str, str] = {
    word: unit for word, unit in UNIT_ALIASES.items() if unit not in _TIME_UNITS
}
CONV_TARGETS.update(
    {
        "/km": "_pace_km",
        "min/km": "_pace_km",
        "/mi": "_pace_mi",
        "min/mi": "_pace_mi",
    }
)
