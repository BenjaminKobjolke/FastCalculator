from engine import evaluate
from gui.commands import last_result_text
from gui.document_evaluator import evaluate_document, format_result


def test_total_adds_final_values_from_completed_singleton_groups() -> None:
    results = evaluate_document("5 * 3\n\n7 * 5\n\n$total")

    assert results[-1].success
    assert format_result(results[-1], "$total") == "50"
    assert results[1].error == "empty"
    assert results[3].error == "empty"


def test_total_ignores_the_unfinished_group_until_a_blank_line_closes_it() -> None:
    results = evaluate_document("10\n\n20\n$total")

    assert format_result(results[-1], "$total") == "10"
    completed = evaluate_document("10\n\n20\n\n$total")
    assert format_result(completed[-1], "$total") == "30"


def test_total_counts_adjusted_group_quantities_once() -> None:
    results = evaluate_document("100\n$sum - 5%\n\n50\n- 5.00\n\n$total")

    assert format_result(results[-1], "$total") == "140"


def test_total_readouts_do_not_contribute_but_assignments_and_previous_work() -> None:
    results = evaluate_document("10\n\n$total\n$total\n\n20\n\n$total\nsaved = $total\n$prev")

    assert format_result(results[2], "$total") == "10"
    assert format_result(results[3], "$total") == "10"
    assert format_result(results[8], "$total") == "30"
    assert results[9].success and results[9].value == 30


def test_total_scope_binding_is_document_local() -> None:
    assert not evaluate("$total", {}).success


def test_empty_history_and_repeated_empty_groups_add_nothing() -> None:
    assert format_result(evaluate_document("$total")[0], "$total") == "0"
    results = evaluate_document("\n \t\n\n$total")
    assert format_result(results[-1], "$total") == "0"


def test_completed_zero_quantity_keeps_its_physical_dimension() -> None:
    results = evaluate_document("1 km\n- 1 km\n\n$total")

    assert results[-1].kind == "distance"
    assert format_result(results[-1], "$total") == "0 km"


def test_total_readout_and_assignment_do_not_add_to_following_group() -> None:
    results = evaluate_document("10\n\n$total + 5\nsaved = $total\n\n20\n\n$total")

    assert results[2].value == 15
    assert results[3].value == 10
    assert format_result(results[-1], "$total") == "30"


def test_total_inside_a_function_call_is_a_readout() -> None:
    results = evaluate_document("16\n\nsqrt($total)\n\n$total")

    assert results[2].value == 4
    assert format_result(results[-1], "$total") == "16"


def test_unit_conflict_is_reported_inside_a_function_call() -> None:
    results = evaluate_document("5 km\n\n20 min\n\nsqrt($total)")

    assert results[-1].error == "grand-total-unit-conflict"


def test_readout_only_group_does_not_create_a_subtotal_or_inflate_total() -> None:
    results = evaluate_document("10\n\n$total\n\n$total")

    assert results[2].value == 10
    assert results[3].error == "empty"
    assert format_result(results[4], "$total") == "10"


def test_shared_unknown_labels_survive_but_conflicting_labels_are_omitted() -> None:
    same = evaluate_document("5 apples\n\n3 apples\n\n$total")[-1]
    different = evaluate_document("5 apples\n\n3 oranges\n\n$total")[-1]

    assert format_result(same, "$total") == "8 apples"
    assert format_result(different, "$total") == "8"


def test_currency_groups_add_with_explicit_injected_rates() -> None:
    results = evaluate_document("10 usd in eur\n\n20 usd in eur\n\n$total", {"USD": 1.25})

    assert results[-1].kind == "money"
    assert results[-1].value == 24
    assert results[-1].unit == "€"


def test_mixed_completed_group_dimensions_fail_without_stale_assignment() -> None:
    lines = "5 km\n\n20 min\n\nsaved = $total\n\nsaved\n$total\n1 + 1"
    results = evaluate_document(lines)

    assert not results[4].success
    assert results[4].error == "grand-total-unit-conflict"
    assert not results[6].success
    assert not results[7].success
    assert results[8].success and results[8].value == 2
    assert last_result_text(["$total"], [results[7]]) == ""


def test_compatible_completed_units_are_added() -> None:
    results = evaluate_document("1 km\n\n500 m\n\n$total")

    assert format_result(results[-1], "$total") == "1500 m"


def test_total_keeps_the_ast_whitelist_security_boundary() -> None:
    lines = ["$total + $unknown", "$total.__class__", "$total[0]", "__import__('os')($total)"]
    for line in lines:
        result = evaluate_document(f"2\n\n{line}")[-1]
        assert not result.success
