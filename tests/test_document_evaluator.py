"""Tests for document evaluation: scope flow, group totals and continuations.

Rendering of the results is covered in `tests/test_document_formatting.py`.
"""

import pytest

from gui.document_evaluator import evaluate_document, format_result


def test_scope_flows_between_lines() -> None:
    results = evaluate_document("x = 10\nx hoch 2\nx + 5")
    assert results[0].value == 10
    assert results[1].value == 100
    assert results[2].value == 15


def test_signed_time_assignment_and_pace_adjustment_share_document_scope() -> None:
    results = evaluate_document("delta = -0:40\ndelta\npace = 8:00 /mi\npace + 45 s")
    assert results[0].success and results[0].value == -40
    assert results[1].success and results[1].value == -40
    assert results[3].kind == "pace" and results[3].unit == "/mi"
    assert results[3].quantity is not None
    assert results[3].quantity.mag == pytest.approx(525 / 1609.344)


def test_deleting_source_line_breaks_dependents() -> None:
    # no "x = ..." line -> "x hoch 2" can no longer resolve x
    results = evaluate_document("x hoch 2")
    assert not results[0].success


def test_blank_and_error_lines_format_empty() -> None:
    results = evaluate_document("\nfoo +\n2 + 2")
    assert format_result(results[0]) == ""  # blank line
    assert format_result(results[1]) == ""  # syntax error
    assert format_result(results[2]) == "4"


def test_sum_totals_results_above() -> None:
    results = evaluate_document("10\n20\n$sum")
    assert results[2].value == 30


def test_sum_excludes_current_and_below() -> None:
    # $sum on the first line sees nothing above it -> 0.
    results = evaluate_document("$sum\n10")
    assert results[0].value == 0


def test_sum_counts_assignment_values() -> None:
    results = evaluate_document("x = 5\n10\n$sum")
    assert results[2].value == 15


def test_percent_display_keeps_raw_value_in_running_sum() -> None:
    results = evaluate_document("0.25 in %\n0.5\n$sum")

    assert results[-1].value == pytest.approx(0.75)


def test_assignment_group_has_no_automatic_total() -> None:
    results = evaluate_document("rent = 1350\nshare = rent / 3\nshare + 45\n")
    assert not results[3].success


def test_one_assignment_suppresses_group_total() -> None:
    results = evaluate_document("x = 5\n10\n20\n")
    assert not results[3].success


def test_prev_skips_suppressed_group_total() -> None:
    results = evaluate_document("x = 5\n10\n\n$prev")
    assert results[3].value == 10


def test_assignment_flag_resets_for_next_group() -> None:
    results = evaluate_document("x = 5\n10\n\n1\n2\n")
    assert results[5].value == 3


def test_sum_resets_at_blank_line() -> None:
    results = evaluate_document("10\n20\n\n5\n$sum")
    assert results[4].value == 5  # only the group after the blank line


def test_sum_is_zero_at_start_of_new_group() -> None:
    results = evaluate_document("10\n20\n\n$sum")
    assert results[3].value == 0


def test_sum_ignores_error_lines() -> None:
    results = evaluate_document("10\nfoo +\n$sum")
    assert results[2].value == 10


def test_prev_uses_nearest_prior_value_across_blank_lines() -> None:
    results = evaluate_document("10\n\n20\nfoo +\n$prev")
    assert results[4].value == 20


def test_prev_uses_shown_group_total_as_prior_value() -> None:
    results = evaluate_document("10\n20\n\n$prev")
    assert results[3].value == 30


def test_prev_fails_on_first_line() -> None:
    results = evaluate_document("$prev")
    assert not results[0].success


def test_avg_is_mean_of_current_group_values() -> None:
    results = evaluate_document("10\n20\n$avg")
    assert results[2].value == 15


def test_avg_preserves_group_units() -> None:
    results = evaluate_document("5 km\n3 km\n$avg")
    assert format_result(results[2], "$avg") == "4 km"


def test_mass_result_uses_four_significant_figure_display() -> None:
    result = evaluate_document("5 lb in kg")[0]
    assert format_result(result, "5 lb in kg") == "2.268 kg"


def test_avg_fails_before_current_group_has_values() -> None:
    results = evaluate_document("$avg")
    assert not results[0].success


def test_average_row_does_not_change_group_total_or_average_denominator() -> None:
    results = evaluate_document("10\n20\n$avg\n30\n$avg\n")

    assert [results[index].value for index in (2, 4)] == [15, 20]
    assert results[5].value == 60


def test_repeated_average_rows_do_not_change_sum_or_denominator() -> None:
    results = evaluate_document("10\n20\n$avg\n$avg\n$sum")

    assert [results[index].value for index in (2, 3, 4)] == [15, 15, 30]


def test_previous_result_chain_advances_without_adding_derived_rows() -> None:
    results = evaluate_document("10\n20\n$avg\n$prev + 5\n$prev * 2\n$sum")

    assert [results[index].value for index in (2, 3, 4, 5)] == [15, 20, 40, 30]


def test_previous_result_calculation_does_not_change_group_total() -> None:
    results = evaluate_document("100\n200\nCheck: $prev - 20%\n$sum\n")

    assert results[2].value == 160
    assert results[3].value == 300
    assert results[4].value == 300


def test_previous_result_row_does_not_satisfy_automatic_total_threshold() -> None:
    results = evaluate_document("10\n$prev\n")

    assert results[1].value == 10
    assert not results[2].success


def test_derived_rows_in_new_group_do_not_create_totals_or_statistics() -> None:
    results = evaluate_document("10\n20\n\n$prev\n$avg\n")

    assert results[2].value == 30
    assert results[3].value == 30
    assert not results[4].success
    assert not results[5].success


def test_derived_assignments_do_not_count_but_later_variable_rows_do() -> None:
    results = evaluate_document("10\n20\na = $avg\nb = $prev\n$sum\na\n$sum\nb")

    assert [results[index].value for index in (2, 3, 4, 5, 6, 7)] == [
        15,
        15,
        30,
        15,
        45,
        15,
    ]


def test_derived_rows_do_not_change_group_units_or_display_labels() -> None:
    results = evaluate_document("5 km\n3 km\n$avg\n$avg / 1 km\n")

    assert results[2].quantity is not None and results[2].quantity.mag == pytest.approx(4000)
    assert results[3].value == 4
    assert format_result(results[4]) == "8 km"

    labelled = evaluate_document("60 Watt\n100 Watt\n$avg + 0 apples\n")
    assert format_result(labelled[3]) == "160 Watt"


@pytest.mark.parametrize("label", ["$avg", "$prev", "Note $avg", "Note $prev"])
def test_inline_token_in_item_label_does_not_make_it_derived(label: str) -> None:
    results = evaluate_document(f"10\n{label}: 20\n$sum\n")

    assert [result.value for result in results] == [10, 20, 30, 30]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("10\n20\n$sum + $avg\n", 45),
        ("10\n20\n$sum + $prev\n", 50),
        ("10\n20\n- $avg\n", 15),
    ],
)
def test_running_total_continuation_takes_precedence_over_derived_rows(
    text: str, expected: float
) -> None:
    results = evaluate_document(text)

    assert results[-1].value == expected
    assert results[-2].value == expected


def test_sum_percent_example() -> None:
    # The plan's worked example: 2000 - 5% of 2000.
    results = evaluate_document("Angebot: 2000\nRabatt: $sum - 5%")
    assert results[1].value == 1900


@pytest.mark.parametrize("line, expected", [
    ("15.5% of 200", "31"), ("15,5% of 200", "31"),
    ("7.5% of 80", "6"), ("12.5% of 80", "10"),
    ("200 * 15.5%", "31"), ("15.5% of 200.00", "31.00"),
    ("15,625% of 200", "31,25"), ("15.5 percent of 200", "31"),
    ("15.5%", "0.155"), ("10.500 % 3", "1.500"),
    ("34.234,8 + 19.555%", "40.929,4"), ("1.234.567 + 19,5%", "1.475.307,565"),
    ("1.234,5% of 200", "2.469"),
])
def test_percent_rate_does_not_set_result_precision(line: str, expected: str) -> None:
    result = evaluate_document(line)[0]
    assert format_result(result, line) == expected


def test_leading_operator_continues_running_total() -> None:
    # The reported case: "- 4000" under "2000 plus 2000" means 4000 - 4000.
    results = evaluate_document("2000 plus 2000\n- 4000")
    assert results[0].value == 4000
    assert results[1].value == 0


def test_leading_multiply_uses_running_total() -> None:
    # Leading "*" was a syntax error before; now it multiplies the sum.
    results = evaluate_document("10\n20\n* 2")
    assert results[2].value == 60


def test_leading_operator_resets_after_blank_line() -> None:
    # A blank line starts a new group -> sum is 0 -> "- 5" is just -5.
    results = evaluate_document("10\n\n- 5")
    assert results[2].value == -5


def test_leading_operator_on_single_line_is_unary() -> None:
    # No lines above -> sum is 0 -> "-5" stays -5.
    results = evaluate_document("-5")
    assert results[0].value == -5


def test_leading_percent_applies_to_running_total() -> None:
    results = evaluate_document("10\n+ 5%")
    assert results[1].value == 10.5


def test_leading_percent_word_applies_to_running_total() -> None:
    results = evaluate_document("5 plus 5\nminus 10 percent")
    assert [r.value for r in results] == [10, 9]


def test_leading_operator_continuation_replaces_running_total() -> None:
    # The reported case: "*3" should continue from the shown "0", not
    # double-count the pre-subtraction total (100 * 3 = 300 is wrong).
    results = evaluate_document("100\n-100\n*3")
    assert [r.value for r in results] == [100, 0, 0]


def test_continuation_result_feeds_later_sum() -> None:
    # A leading-operator line's result (not the pre-continuation total) is
    # what a later "$sum" sees.
    results = evaluate_document("2000 plus 2000\n- 4000\n$sum")
    assert results[2].value == 0


def test_leading_word_operator_continuation_replaces_running_total() -> None:
    # Word operators ("mal") normalize to "*" before the leading-op check;
    # the continuation flag must fire for them too, not just symbol operators.
    results = evaluate_document("10\n20\nmal 2")
    assert [r.value for r in results] == [10, 20, 60]
