from datetime import date

from gui.document_evaluator import evaluate_document, format_result


def test_blank_lines_close_groups_and_keep_scope_and_previous_readouts() -> None:
    text = "x = 4\n2\n\n\n$prev + x\n3\n\n"
    results = evaluate_document(text)

    assert len(results) == len(text.split("\n"))
    assert results[2].error == "empty"  # assignment suppresses its subtotal
    assert results[3].error == "empty"
    assert results[4].value == 6
    assert results[6].error == "empty"
    assert results[7].error == "empty"


def test_statistics_category_continuations_and_completed_total_transition() -> None:
    text = "Food: 10\nFuel: 5\n$avg\n$sum + 5\n\nFood: 2\n$sum(Food)\n\n$total"
    results = evaluate_document(text)

    assert [results[index].value for index in (2, 3, 5, 6, 8)] == [7.5, 20, 2, 12, 22]
    assert results[6].category_references == ("Food",)
    assert format_result(results[8], "$total") == "22"


def test_failures_comparisons_percent_ratios_and_assignments_keep_result_slots() -> None:
    text = "2\nmissing + 1\n2 < 3\nflag = 1\n50 as % of 200\nflag\n$sum"
    results = evaluate_document(text)

    assert len(results) == len(text.split("\n"))
    assert results[1].error is not None
    assert results[2].kind == "bool" and results[2].value == 1
    assert results[3].assigned_name == "flag"
    assert results[4].kind == "percent_ratio" and not results[4].contributes_to_total
    assert results[5].value == 1
    assert results[6].value == 4


def test_signed_time_and_pace_date_offsets_and_each_call_start_fresh() -> None:
    first = evaluate_document("-0:30\n8:00 /km\n\n-0:15", today=date(2026, 12, 19))
    second = evaluate_document("$prev\ntoday + 2 days", today=date(2026, 12, 19))

    assert first[0].kind == "time" and first[0].value == -30
    assert first[1].kind == "pace"
    assert first[3].kind == "time" and first[3].value == -15
    assert not second[0].success
    assert second[1].calendar_date == date(2026, 12, 21)
