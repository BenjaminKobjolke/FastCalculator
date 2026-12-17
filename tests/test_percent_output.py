"""Tests for display-only percent output suffixes."""

from __future__ import annotations

import pytest

from engine import evaluate
from engine.phrases import split_percent_output


@pytest.mark.parametrize(
    ("text", "expression", "is_percent"),
    [
        ("0.25 in %", "0.25", True),
        ("3/8 to %", "3/8", True),
        ("0,25 in Prozent", "0,25", True),
        ("0.25 IN PERCENT", "0.25", True),
        ("19%", "19%", False),
        ("10 % 3", "10 % 3", False),
        ("100 + 19%", "100 + 19%", False),
    ],
)
def test_split_percent_output(text: str, expression: str, is_percent: bool) -> None:
    assert split_percent_output(text) == (expression, is_percent)


def test_evaluator_returns_percent_display_and_raw_quantity() -> None:
    result = evaluate("0.25 in %", {})

    assert result.success and result.kind == "percent"
    assert result.value == pytest.approx(25)
    assert result.quantity is not None and result.quantity.mag == pytest.approx(0.25)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [("3/8 in %", 37.5), ("1.19 in %", 119), ("19% in %", 19)],
)
def test_evaluator_percent_display_values(expression: str, expected: float) -> None:
    result = evaluate(expression, {})

    assert result.success and result.value == pytest.approx(expected)


@pytest.mark.parametrize("expression", ["5 km in %", "10 EUR in %"])
def test_evaluator_rejects_units_for_percent_output(expression: str) -> None:
    assert not evaluate(expression, {}).success


def test_assignment_keeps_original_value_with_percent_output() -> None:
    scope = {}
    result = evaluate("x = 0.25 in %", scope)

    assert result.success and result.assigned_name == "x"
    assert scope["x"].mag == pytest.approx(0.25)
