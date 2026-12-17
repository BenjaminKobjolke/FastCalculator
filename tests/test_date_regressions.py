"""Characterize existing syntax around punctuation-bearing date input."""

from __future__ import annotations

import pytest

from engine import evaluate
from gui.commands import build_copy_text
from gui.document_evaluator import evaluate_document, pane_texts


def test_iso_shaped_bare_input_remains_subtraction() -> None:
    result = evaluate("2027 - 3 - 1", {})

    assert result.success and result.value == 2023
    assert not evaluate("2027-03-01", {}).success


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("1.000", 1.0),
        ("34.234,89", 34234.89),
        ("34,234.89", 34234.89),
        ("min(3;9;1)", 1.0),
    ],
)
def test_punctuation_and_function_syntax_are_preserved(
    expression: str, expected: float
) -> None:
    result = evaluate(expression, {})

    assert result.success and result.value == pytest.approx(expected)


def test_time_units_remain_distinct_and_evaluable() -> None:
    result = evaluate("1 h 30 min", {})

    assert result.success and result.value == 5400
    assert result.kind == "time"


def test_numeric_document_totals_and_copy_eligibility_are_preserved() -> None:
    lines = ["10", "20"]
    results = evaluate_document("\n".join(lines) + "\n")

    assert results[-1].value == 30
    assert build_copy_text(lines, results) == "10 = 10\n20 = 20"


def test_document_scope_accepts_dates_without_breaking_numeric_rendering() -> None:
    lines = ["trip = @2027-07-12", "trip - @2027-07-01"]
    results = evaluate_document("\n".join(lines))

    assert results[0].success
    assert results[1].success
    assert results[1].value == 11
    assert len(pane_texts(lines, results, currency_hint="currency")) == 2
