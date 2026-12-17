"""Source style tracking for variables, inline values and document history."""

from engine import EvalResult, evaluate
from gui.commands import build_copy_text, last_result_text
from gui.document_evaluator import evaluate_document, inherited_styles, pane_texts
from gui.result_formatting import Style, format_result


def _render(text: str) -> tuple[list[str], list[EvalResult], list[Style | None], list[str]]:
    lines = text.split("\n")
    results = evaluate_document(text)
    styles = inherited_styles(lines, results)
    display = pane_texts(lines, results, currency_hint="")
    return lines, results, styles, display


def test_variables_keep_assignment_style_across_blank_groups() -> None:
    lines, results, styles, display = _render("price = 20,00\n\nprice / 4")

    assert results[2].value == 5
    assert display == ["20,00", "", "5,00"]
    assert format_result(results[2], lines[2], styles[2]) == "5,00"


def test_prev_keeps_displayed_total_style_across_blank_line() -> None:
    lines, results, styles, display = _render(
        "First: 82,40\nSecond: 95,10\nThird: 77,25\nFourth: 101,65\n\nPer week: $prev / 4"
    )

    assert results[4].value == 356.4
    assert results[5].value == 89.1
    assert display[4] == "356,40"
    assert display[5] == "89,10"
    assert format_result(results[5], lines[5], styles[5]) == "89,10"


def test_prev_style_survives_empty_blanks_errors_and_comparisons() -> None:
    _, results, _, display = _render(
        "Price: 20,00\n\n\ninvalid +\n5 == 5\n\n$prev / 4"
    )

    assert results[-1].value == 5
    assert display[-1] == "5,00"


def test_successful_plain_zero_replaces_previous_decimal_style() -> None:
    _, results, _, display = _render("price = 20,00\n0\n$prev / 2")

    assert results[-1].value == 0
    assert display[-1] == "0"


def test_receipt_variables_render_the_grand_total_with_source_decimals() -> None:
    text = (
        "Bread: 3.49\nCheese: 4.79\nMilk: 12.78\n"
        "groceries = $sum - 5%\n\n"
        "Screw: 20.60\nNails: 15.00\n"
        "hardware = $sum - 5.00\n\n"
        "Both shops: groceries + hardware"
    )
    lines, results, styles, display = _render(text)

    assert results[3].value == 20.007
    assert results[7].value == 30.6
    assert results[9].value == 50.607
    assert display[3] == "20.01"
    assert display[7] == "30.60"
    assert display[9] == "50.61"
    assert last_result_text(lines, results, styles) == "50.61"
    assert build_copy_text(lines, results, styles).endswith(
        "Both shops: groceries + hardware = 50.61"
    )


def test_self_reassignment_uses_previous_style_and_success_changes_it() -> None:
    _, results, styles, display = _render(
        "price = 20,00\nprice = price / 2\nprice / 4.000\nprice = 5.0\nprice / 2"
    )

    assert [results[index].value for index in (1, 2, 4)] == [10, 2.5, 2.5]
    assert display[1] == "10,00"
    assert display[2] == "2.500"
    assert display[4] == "2.5"
    assert styles[1] == Style(",", 2, False)


def test_failed_reassignment_preserves_prior_value_and_style() -> None:
    _, results, _, display = _render("price = 20,00\nprice = 1 / 0\nprice / 4")

    assert not results[1].success
    assert results[2].value == 5
    assert display[2] == "5,00"


def test_plain_reference_does_not_inherit_unrelated_group_style() -> None:
    _, _, _, display = _render("unrelated = 20,00\n\nplain = 5\nplain + 1")

    assert display[3] == "6"


def test_mixed_references_merge_max_places_and_last_styled_separator() -> None:
    _, _, _, display = _render(
        "comma = 1,20\ndot = 2.345\ncomma + dot"
    )

    assert display[2] == "3.545"


def test_plain_reference_does_not_clear_another_sources_decimal_style() -> None:
    _, _, _, display = _render("styled = 1,20\nplain = 2\nstyled + plain")

    assert display[2] == "3,20"


def test_last_styled_reference_supplies_separator_and_grouping() -> None:
    _, _, _, display = _render("comma = 1,20\ndot = 2.345\ndot + comma")

    assert display[2] == "3,545"


def test_grouped_variable_style_flows_to_its_result() -> None:
    _, _, _, display = _render("price = 12.345,00\nprice / 2")

    assert display[1] == "6.172,50"


def test_explicit_decimals_win_over_prev_style_and_round_remains_display_only() -> None:
    _, results, _, display = _render("20,00\n\n$prev / 4.0")

    assert results[2].value == 5
    assert display[2] == "5.0"


def test_explicit_dot_decimals_win_over_inherited_comma_for_unit_quantities() -> None:
    line = "1.5 km * 1.5"
    result = evaluate(line, {})

    assert format_result(result, line, Style(",", 2, False)) == "2.25 km"
    assert format_result(result, "distance", Style(",", 2, False)) == "2,25 km"


def test_round_cap_trims_inherited_decimals_without_changing_quantity() -> None:
    lines = ["20,00", "", "$prev / 4"]
    results = evaluate_document("\n".join(lines))

    assert pane_texts(lines, results, currency_hint="", max_decimals=1)[2] == "5,0"
    assert results[2].value == 5


def test_recalculation_rebuilds_variable_style_bindings() -> None:
    original = evaluate_document("price = 20,00\nprice / 4")
    edited = evaluate_document("price = 20\nprice / 4")
    deleted = evaluate_document("price / 4")

    assert original[1].value == 5
    assert edited[1].value == 5
    assert not deleted[0].success
    assert inherited_styles(["price / 4"], deleted) == [None]
