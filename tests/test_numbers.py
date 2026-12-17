"""Unit tests for thousands-separator handling (`engine/numbers.py`)."""

from __future__ import annotations

import pytest

from engine.numbers import expand_magnitudes, grouping_separator, strip_grouping
from engine.words import MAGNITUDE_WORDS


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Unambiguous: a group plus a decimal part using the other separator.
        ("34.234,89", "34234.89"),
        ("34,234.89", "34234.89"),
        ("1.234.567,89", "1234567.89"),
        ("1,234,567.89", "1234567.89"),
        # Unambiguous: two or more groups, no decimal part.
        ("1.234.567", "1234567"),
        ("1,234,567", "1234567"),
        # Ambiguous single group -> left for the plain decimal rules.
        ("1.000", "1.000"),
        ("1,000", "1,000"),
        ("3,5", "3,5"),
        ("3.5", "3.5"),
        # Not a group at all: the run after the separator is not exactly 3 digits.
        ("1.2345", "1.2345"),
        ("1.23", "1.23"),
    ],
)
def test_strip_grouping_table(raw: str, expected: str) -> None:
    assert strip_grouping(raw) == expected


def test_grouping_inside_an_expression() -> None:
    assert strip_grouping("34.234,89 + 19% - 1.000") == "34234.89 + 19% - 1.000"


def test_negative_amount_keeps_its_sign() -> None:
    assert strip_grouping("-1.234,50") == "-1234.50"


def test_semicolon_arguments_are_not_grouping() -> None:
    # The ';' -> ',' rewrite happens later in normalize(), so this must run first.
    assert strip_grouping("min(1;234;567)") == "min(1;234;567)"


def test_time_literal_untouched() -> None:
    assert strip_grouping("12:30 + 1:45") == "12:30 + 1:45"


def test_modulo_untouched() -> None:
    assert strip_grouping("10 % 3") == "10 % 3"


@pytest.mark.parametrize(
    ("line", "separator"),
    [
        ("34.234,89", "."),
        ("34,234.89", ","),
        ("1.234.567", "."),
        ("1,234,567", ","),
        ("1.000", None),
        ("3,5", None),
        ("100 + 19%", None),
    ],
)
def test_grouping_separator(line: str, separator: str | None) -> None:
    assert grouping_separator(line) == separator


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("500k", "500000"), ("500 K", "500000"), ("1M", "1000000"),
     ("1,5k", "1500"), ("1.2345k", "1234.5"), ("1,2345k", "1234,5"),
     ("10x5k", "10x5000")],
)
def test_expand_magnitudes(raw: str, expected: str) -> None:
    assert expand_magnitudes(raw) == expected


@pytest.mark.parametrize("word,factor", MAGNITUDE_WORDS.items())
@pytest.mark.parametrize("spaced", [False, True])
def test_expand_each_magnitude(word: str, factor: int, spaced: bool) -> None:
    separator = " " if spaced else ""
    assert expand_magnitudes(f"2{separator}{word}") == str(2 * factor)


@pytest.mark.parametrize(
    "raw", ["400 m", "5 km", "5 kg", "12 kmh", "5 mm", "5 min", "x2k", "3 * k", "5 kilo"]
)
def test_expand_magnitudes_leaves_units_and_names(raw: str) -> None:
    assert expand_magnitudes(raw) == raw
