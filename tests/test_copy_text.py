"""Unit tests for the clipboard text builders (`gui/commands.py`)."""

from __future__ import annotations

from datetime import date

from engine import EvalResult
from gui.commands import build_copy_text, last_result_text, result_command_text
from gui.document_evaluator import evaluate_document
from gui.result_formatting import Style


def test_build_copy_text_pairs_non_empty_success_lines() -> None:
    lines = ["5 mal 5", "", "price = 20", "not math !!"]
    results = [
        EvalResult.ok(25),
        EvalResult.ok(0),  # empty line: skipped because line.strip() == ""
        EvalResult.ok(20, assigned_name="price"),
        EvalResult.fail("syntax"),
    ]
    assert build_copy_text(lines, results) == "5 mal 5 = 25\nprice = 20"


def test_build_copy_text_all_empty() -> None:
    assert build_copy_text(["", "  "], [EvalResult.fail("x"), EvalResult.fail("x")]) == ""


def test_last_result_text_returns_last_success() -> None:
    lines = ["a", "b", "c"]
    results = [EvalResult.ok(1), EvalResult.ok(20), EvalResult.fail("x")]
    assert last_result_text(lines, results) == "20"


def test_last_result_text_empty_when_none_succeed() -> None:
    assert last_result_text(["a"], [EvalResult.fail("x")]) == ""
    assert last_result_text([], []) == ""


def test_last_result_text_rounds_to_input_decimals() -> None:
    # Matches the display: "11.99+19%" shows 14.27, not the raw 14.2681.
    assert last_result_text(["11.99+19%"], [EvalResult.ok(14.2681)]) == "14.27"


def test_build_copy_text_applies_inherited_style() -> None:
    # A "$sum" line inherits the group's ",00" so the clipboard matches the pane.
    lines = ["Angebot: 2000,00", "Discount: $sum - 35%"]
    results = [EvalResult.ok(2000), EvalResult.ok(1300)]
    styles: list[Style | None] = [None, Style(",", 2, grouped=False)]
    assert build_copy_text(lines, results, styles) == (
        "Angebot: 2000,00 = 2000,00\nDiscount: $sum - 35% = 1300,00"
    )


def test_last_result_text_applies_inherited_style() -> None:
    lines = ["Angebot: 2000,00", "Discount: $sum - 35%"]
    results = [EvalResult.ok(2000), EvalResult.ok(1300)]
    styles: list[Style | None] = [None, Style(",", 2, grouped=False)]
    assert last_result_text(lines, results, styles) == "1300,00"


def test_last_result_text_honors_max_decimals() -> None:
    assert last_result_text(["10/3"], [EvalResult.ok(10 / 3)], max_decimals=2) == "3.33"


def test_build_copy_text_renders_bool_text() -> None:
    assert build_copy_text(["5 == 5"], [EvalResult.from_bool(True, "true")]) == "5 == 5 = true"


def test_last_result_text_renders_bool_text() -> None:
    assert last_result_text(["5 ist gleich 5"], [EvalResult.from_bool(True, "wahr")]) == "wahr"


def test_build_copy_text_honors_max_decimals() -> None:
    lines = ["10/3"]
    results = [EvalResult.ok(10 / 3)]
    assert build_copy_text(lines, results, max_decimals=2) == "10/3 = 3.33"


def test_percent_ratio_copy_keeps_display_and_assignment_behavior() -> None:
    lines = ["r = 50 as % of 200", "50 as % of 200"]
    results = evaluate_document("\n".join(lines))

    assert build_copy_text(lines, results) == "r = 50 as % of 200\n50 as % of 200 = 25%"
    assert last_result_text(lines, results) == "25%"


def test_percent_rate_copy_uses_amount_precision_and_rate_separator() -> None:
    lines = ["15,625% of 200", "15.5% of 200.00"]
    results = evaluate_document("\n".join(lines))
    assert build_copy_text(lines, results) == (
        "15,625% of 200 = 31,25\n15.5% of 200.00 = 31.00"
    )
    assert last_result_text(lines, results) == "31.00"


def test_date_results_are_copyable_even_without_numeric_values() -> None:
    lines = ["@2027-03-01", "today"]
    results = evaluate_document("\n".join(lines), today=date(2026, 12, 17))

    assert build_copy_text(lines, results) == (
        "@2027-03-01 = Mon, 2027-03-01\ntoday = Thu, 2026-12-17"
    )
    assert last_result_text(lines, results) == "Thu, 2026-12-17"


def test_copy_text_keeps_zero_and_false_but_skips_failure_and_blank() -> None:
    lines = ["0", "1 == 2", "bad", ""]
    results = [
        EvalResult.ok(0),
        EvalResult.from_bool(False, "false"),
        EvalResult.fail("bad"),
        EvalResult.fail("blank"),
    ]

    assert build_copy_text(lines, results) == "0 = 0\n1 == 2 = false"
    assert last_result_text(lines, results) == "false"


def test_result_command_text_selects_the_text_for_each_command() -> None:
    lines = ["10/3", "@2027-03-01"]
    results = evaluate_document("\n".join(lines), today=date(2026, 12, 17))

    assert result_command_text("/copy", lines, results, 2) == (
        "10/3 = 3.33\n@2027-03-01 = Mon, 2027-03-01"
    )
    assert result_command_text("/copy-last", lines, results, 2) == "Mon, 2027-03-01"
    assert result_command_text("/paste-last-result", lines, results, 2) == "@2027-03-01"
    assert result_command_text("/paste-last-result", lines[:1], results[:1], 2) == "3.33"
    assert result_command_text("/paste-last-result", [], [], 2) == ""
