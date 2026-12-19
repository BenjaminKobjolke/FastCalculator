"""Direct AST coverage for the expression walker's security boundary."""

import ast
from datetime import date

import pytest

from engine.dates import CalendarOffset
from engine.errors import UnsafeExpressionError
from engine.units import Quantity
from engine.walker import eval_node


def _eval(source: str, today: date | None = None):
    return eval_node(ast.parse(source, mode="eval").body, {}, today)


@pytest.mark.parametrize(
    "source",
    [
        "'text'",
        "True",
        "object.attr",
        "[1][0]",
        "lambda: 1",
        "[x for x in [1]]",
        "1 < 2 < 3",
        "(lambda: 1)()",
        "round(1, ndigits=2)",
        "round(*[1])",
        "1 // 2",
        "~1",
    ],
)
def test_eval_node_rejects_non_whitelisted_ast(source: str) -> None:
    with pytest.raises(UnsafeExpressionError):
        _eval(source)


@pytest.mark.parametrize(
    "source",
    [
        "_date(2026, 1)",
        "_relative()",
        "_calendar_day(1)",
        "_pct()",
        "_time(1, 2)",
        "_to(1)",
        "_to(_date(2026, 1, 1), 1)",
        "sqrt(_date(2026, 1, 1))",
    ],
)
def test_internal_calls_reject_invalid_arity_and_argument_types(source: str) -> None:
    with pytest.raises((UnsafeExpressionError, ValueError)):
        _eval(source, date(2026, 1, 1))


def test_eval_node_keeps_numeric_date_offset_conversion_and_function_calls() -> None:
    number = _eval("1 + 2 * 3")
    shifted = _eval("_date(2026, 1, 2) + _calendar_day(2, 1)")
    offset = _eval("_calendar_month(1, 1) + _calendar_day(2, 1)")
    converted = _eval("_to(1000 * m, 1 * km)")
    function = _eval("sqrt(9)")

    assert isinstance(number, Quantity) and number.mag == 7
    assert shifted == date(2026, 1, 4)
    assert offset == CalendarOffset(months=1, days=2)
    assert isinstance(converted, Quantity) and converted.unit is not None
    assert isinstance(function, Quantity) and function.mag == 3
