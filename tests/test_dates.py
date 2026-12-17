"""Pure calendar value models and calendar-day quantity behavior."""

from __future__ import annotations

import ast
from collections.abc import Callable
from datetime import date

import pytest

from engine.dates import (
    CalendarOffset,
    date_difference_days,
    day_offset,
    month_offset,
    shift_date,
)
from engine import Scope, evaluate
from engine.units import (
    CALENDAR_DAY,
    UNITS,
    Quantity,
    apply_binop,
    convert,
    render,
    unit_quantity,
)
from gui.document_evaluator import evaluate_document


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (date(2027, 3, 1), date(2027, 3, 1), 0),
        (date(2027, 3, 1), date(2027, 3, 5), 4),
        (date(2027, 3, 5), date(2027, 3, 1), -4),
        (date.min, date.max, 3652058),
    ],
)
def test_date_difference_is_signed_elapsed_calendar_days(
    start: date, end: date, expected: int
) -> None:
    assert date_difference_days(start, end) == expected


@pytest.mark.parametrize(
    ("start", "offset", "expected"),
    [
        (date(2027, 1, 31), month_offset(1), date(2027, 2, 28)),
        (date(2028, 1, 31), month_offset(1), date(2028, 2, 29)),
        (date(2028, 2, 29), month_offset(12), date(2029, 2, 28)),
        (date(2027, 1, 31), month_offset(-1), date(2026, 12, 31)),
        (date(2027, 1, 31), month_offset(2), date(2027, 3, 31)),
        (
            date(2027, 1, 31),
            month_offset(1) + day_offset(1),
            date(2027, 3, 1),
        ),
    ],
)
def test_month_shifts_clamp_then_apply_days(
    start: date, offset: CalendarOffset, expected: date
) -> None:
    assert shift_date(start, offset) == expected


def test_successive_month_shifts_start_from_clamped_date() -> None:
    january_31 = date(2027, 1, 31)

    assert shift_date(shift_date(january_31, month_offset(1)), month_offset(1)) == date(
        2027, 3, 28
    )
    assert shift_date(january_31, month_offset(2)) == date(2027, 3, 31)


@pytest.mark.parametrize(
    "factory_call",
    [
        lambda: month_offset(1.5),
        lambda: month_offset(float("inf")),
        lambda: month_offset(float("nan")),
        lambda: day_offset(0.5),
        lambda: day_offset(float("-inf")),
    ],
)
def test_calendar_offsets_require_finite_integral_values(
    factory_call: Callable[[], CalendarOffset],
) -> None:
    with pytest.raises(ValueError):
        factory_call()


def test_calendar_offset_arithmetic_and_bounds() -> None:
    offset = month_offset(1) + day_offset(2)

    assert offset - day_offset(1) == CalendarOffset(months=1, days=1)
    assert -offset == CalendarOffset(months=-1, days=-2)
    assert shift_date(date.min, day_offset(-1)) is None
    assert shift_date(date.max, day_offset(1)) is None


@pytest.mark.parametrize(
    ("expression", "expected", "unit"),
    [
        ("2 days", 2.0, "days"),
        ("1 day + 2 days", 3.0, "days"),
        ("1 week + 7 days", 14.0, "days"),
        ("2 Wochen", 2.0, "weeks"),
        ("3 Tage", 3.0, "days"),
        ("14 days in weeks", 2.0, "weeks"),
    ],
)
def test_day_and_week_units_evaluate_and_convert(
    expression: str, expected: float, unit: str
) -> None:
    result = evaluate(expression, {})

    assert result.success and result.value == pytest.approx(expected)
    assert result.kind == "calendar-days" and result.unit == unit


def test_calendar_day_quantity_algebra_and_conversion() -> None:
    one_day = unit_quantity(UNITS["day"])
    one_week = unit_quantity(UNITS["week"])

    assert one_day.dim == one_week.dim == CALENDAR_DAY
    assert apply_binop(ast.Add, one_day, one_week).mag == 8
    assert render(convert(one_week, one_day)) == (7.0, "calendar-days", "days")


@pytest.mark.parametrize(
    "expression", ["1 day + 1 h", "1 day + 1 eur", "1 day + 1"]
)
def test_calendar_days_reject_elapsed_time_money_and_plain_numbers(
    expression: str,
) -> None:
    assert not evaluate(expression, {}).success


def test_calendar_day_totals_are_independent_of_other_dimensions() -> None:
    results = evaluate_document("1 day\n1 week\n")

    assert results[-1].quantity == Quantity(8.0, CALENDAR_DAY, UNITS["week"])
    assert results[-1].kind == "calendar-days"


def test_day_and_week_names_stay_reserved_for_assignments() -> None:
    for alias in ("day", "days", "week", "weeks", "Tag", "Tage", "Woche", "Wochen"):
        assert not evaluate(f"{alias} = 3", {}).success


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("@2027-01-01 + 3 days", date(2027, 1, 4)),
        ("@2027-01-08 - 1 week", date(2027, 1, 1)),
        ("today + 2 days", date(2026, 12, 19)),
    ],
)
def test_date_shifts_by_whole_day_quantities(expression: str, expected: date) -> None:
    result = evaluate(expression, {}, today=date(2026, 12, 17))

    assert result.success and result.calendar_date == expected


@pytest.mark.parametrize(
    ("expression", "error"),
    [
        ("@2027-01-01 + 1.5 days", "date shifts require whole days"),
        ("@9999-12-31 + 1 day", "date out of range"),
        ("@2027-01-01 + 3", "unsupported date operation"),
    ],
)
def test_invalid_date_shifts_fail_without_raising(expression: str, error: str) -> None:
    assert evaluate(expression, {}).error == error


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("today + 1 month", date(2027, 1, 17)),
        ("today + 1 year", date(2027, 12, 17)),
        ("today + (1 month + 2 days)", date(2027, 1, 19)),
        ("(1 month + 2 days) + today", date(2027, 1, 19)),
        ("@2027-01-31 + 1 month", date(2027, 2, 28)),
        ("@2028-02-29 + 1 year", date(2029, 2, 28)),
    ],
)
def test_date_offsets_evaluate_in_both_operand_orders(
    expression: str, expected: date
) -> None:
    result = evaluate(expression, {}, today=date(2026, 12, 17))

    assert result.success, result.error
    assert result.calendar_date == expected


def test_marked_date_evaluates_without_a_clock() -> None:
    result = evaluate("@2027-03-01", {})

    assert result.success
    assert result.calendar_date == date(2027, 3, 1)
    assert result.value is None and result.quantity is None
    assert result.displayable and not result.contributes_to_total


@pytest.mark.parametrize("expression", ["1.5 month", "1,5 month", "0.25 years"])
def test_fractional_month_and_year_offsets_are_rejected(expression: str) -> None:
    assert not evaluate(expression, {}).success


def test_relative_date_requires_a_supplied_clock() -> None:
    result = evaluate("today", {})

    assert not result.success
    assert result.error == "relative date requires a supplied date"


def test_date_assignment_can_be_reused_with_relative_date() -> None:
    scope: Scope = {}

    trip = evaluate("trip = @2027-07-12", scope)
    countdown = evaluate("trip - today", scope, today=date(2026, 12, 17))

    assert trip.success and trip.calendar_date == date(2027, 7, 12)
    assert countdown.success, countdown.error
    assert countdown.value == 207
    assert countdown.kind == "calendar-days"


@pytest.mark.parametrize("expression", ["@2027-01-01 < today", "today == today"])
def test_date_comparisons_are_rejected(expression: str) -> None:
    result = evaluate(expression, {}, today=date(2026, 12, 17))

    assert not result.success


def test_calendar_offsets_can_be_assigned_and_reused() -> None:
    scope: Scope = {}

    offset_result = evaluate("vacation = 1 month + 2 days", scope)
    date_result = evaluate("@2027-01-31 + vacation", scope)

    assert offset_result.success
    assert offset_result.calendar_offset == CalendarOffset(months=1, days=2)
    assert offset_result.value is None and offset_result.quantity is None
    assert offset_result.displayable and not offset_result.contributes_to_total
    assert date_result.success, date_result.error
    assert date_result.calendar_date == date(2027, 3, 2)


@pytest.mark.parametrize(
    "name",
    [
        "today", "tomorrow", "yesterday", "heute", "morgen", "gestern",
        "month", "months", "year", "years", "Monat", "Monate", "Jahr", "Jahre",
        "Monaten", "Jahren",
    ],
)
def test_date_words_and_calendar_offsets_are_reserved_for_assignments(name: str) -> None:
    scope: Scope = {}

    result = evaluate(f"{name} = 5", scope)

    assert not result.success
    assert name not in scope
