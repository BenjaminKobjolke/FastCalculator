import pytest

from engine import evaluate
from engine.units import Quantity
from gui.document_evaluator import evaluate_document, format_result, inherited_styles


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("50 as % of 200", 25),
        ("50 as a % of 200", 25),
        ("50 AS A % OF 200", 25),
        ("0 as % of 200", 0),
        ("50 as % of -200", -25),
        ("500 as % of 200", 250),
        ("50,5 as % of 200", 25.25),
        ("Ratio: 50 as % of 200", 25),
    ],
)
def test_percent_ratio_metadata(expression: str, expected: float) -> None:
    result = evaluate(expression, {})

    assert result.success, result.error
    assert result.value == pytest.approx(expected)
    assert result.quantity == Quantity(expected)
    assert result.quantity is not None and not result.quantity.percent
    assert result.kind == "percent_ratio"
    assert not result.contributes_to_total


def test_label_text_does_not_trigger_percent_ratio() -> None:
    result = evaluate("as % of: 50", {})

    assert result.success
    assert result.value == 50
    assert result.kind is None
    assert result.contributes_to_total


def test_ratio_requires_dimensionless_result_and_preserves_failed_assignment() -> None:
    scope = {"rate": Quantity(8)}

    same_units = evaluate("50 km as % of 200 km", {})
    failed = evaluate("rate = 50 km as % of 200", scope)

    assert same_units.success and same_units.value == 25
    assert not failed.success
    assert scope["rate"] == Quantity(8)
    assert evaluate("50 as % of 0", {}).error == "division by zero"


@pytest.mark.parametrize(
    "expression",
    ["unknown(50) as % of 200", "50 as % of unknown(200)", "50 as % of (200).__class__"],
)
def test_percent_ratio_keeps_unsafe_expression_rejection(expression: str) -> None:
    result = evaluate(expression, {})

    assert not result.success


def test_ratio_assignments_keep_plain_numeric_reuse() -> None:
    results = evaluate_document(
        "r = 50 as % of 200\nr\nr * 2\n200 + r\n200 * r / 100"
    )

    assert [result.value for result in results] == [25, 25, 50, 225, 50]
    assert results[0].kind == "percent_ratio"
    assert [format_result(result, line) for result, line in zip(
        results, ["r = 50 as % of 200", "r", "r * 2", "200 + r", "200 * r / 100"], strict=True
    )] == ["25%", "25", "50", "225", "50"]


def test_ratio_becomes_prev_but_does_not_add_to_totals_or_average() -> None:
    results = evaluate_document("100\n200\n50 as % of 200\n$avg\n$sum")
    previous = evaluate_document("50 as % of 200\n\n$prev")

    assert results[2].value == 25
    assert results[3].value == 150
    assert results[4].value == 300
    assert previous[2].value == 25


def test_ratio_rows_do_not_create_or_restart_group_totals() -> None:
    only_ratios = evaluate_document("50 as % of 200\n25 as % of 100\n")
    one_amount = evaluate_document("100\n50 as % of 200\n")
    ratio_assignment = evaluate_document("r = 50 as % of 200\n")
    money = evaluate_document("100 eur\n200 eur\n50 as % of 200\n")
    labelled = evaluate_document("60 Watt\n100 Watt\n50 as % of 200\n")

    assert not only_ratios[2].success
    assert not one_amount[2].success
    assert not ratio_assignment[1].success
    assert money[3].success and money[3].value == 300
    assert money[3].unit == "€"
    assert labelled[3].success and labelled[3].value == 160
    assert labelled[3].unit == "Watt"


def test_ratio_continuation_and_radix_do_not_contribute() -> None:
    continued = evaluate_document("100\n200\n$sum as % of 600\n")
    radix = evaluate_document("100\n200\n50 as % of 200 in hex\n")

    assert continued[2].value == 50
    assert continued[2].continued
    assert continued[3].value == 300
    assert radix[2].kind == "radix"
    assert radix[2].value == 25
    assert not radix[2].contributes_to_total
    assert radix[3].value == 300


def test_percent_ratio_formatting_uses_numeric_style_and_round_cap() -> None:
    results = evaluate_document("1 / 3 as % of 1\n50,00 as % of 200")

    assert format_result(results[0], "1 / 3 as % of 1", max_decimals=2) == "33.33%"
    assert format_result(results[1], "50,00 as % of 200") == "25,00%"
    assert results[0].value == pytest.approx(100 / 3)


def test_percent_ratio_inherits_group_decimal_style() -> None:
    text = "100,00\n200,00\n$sum as % of 600"
    lines = text.split("\n")
    results = evaluate_document(text)
    styles = inherited_styles(lines, results)

    assert format_result(results[2], lines[2], styles[2]) == "50,00%"


def test_ratio_decimals_do_not_feed_completed_total_style() -> None:
    lines = ["100,00", "200,00", "50,000 as % of 200", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[-1], lines[-1], styles[-1]) == "300,00"
