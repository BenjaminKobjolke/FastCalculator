from __future__ import annotations

import pytest

from gui.document_evaluator import evaluate_document, format_result


def test_statistics_describe_prior_values_and_do_not_change_total() -> None:
    lines = "320\n356\n55\n150\n$min\n$max\n$count\n$median\n$avg\n$stdev\n"
    results = evaluate_document(lines)

    assert [format_result(result) for result in results[4:10]] == [
        "55", "356", "4", "235", "220.25", "123.1064072"
    ]
    assert format_result(results[-1]) == "881"


def test_statistic_on_single_value_does_not_create_closing_total() -> None:
    results = evaluate_document("5\n$min\n$stdev\n")

    assert [format_result(result) for result in results] == ["5", "5", "0", ""]


def test_summary_assignment_is_not_added_to_total() -> None:
    results = evaluate_document("10\n20\naverage = $avg\n\n")

    assert format_result(results[-2]) == "30"
    assert results[2].assigned_name == "average"


@pytest.mark.parametrize("name", ["min", "max", "count", "median", "stdev"])
def test_statistics_are_unavailable_before_samples(name: str) -> None:
    results = evaluate_document(f"${name}\n")

    assert not results[0].success


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("$avg", "80 Watt"),
        ("average: $avg", "80 Watt"),
        ("average = $avg", "80 Watt"),
        ("$min", "60 Watt"),
        ("$count", "2"),
    ],
)
def test_direct_statistic_keeps_shared_label_except_count(line: str, expected: str) -> None:
    results = evaluate_document(f"60 Watt\n100 Watt\n{line}")

    assert format_result(results[-1]) == expected


def test_direct_average_drops_mixed_labels() -> None:
    results = evaluate_document("60 Watt\n100 Volt\n$avg")

    assert format_result(results[-1]) == "80"
