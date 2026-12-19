import pytest

from engine.category_references import parse_category_references
from engine.preprocess import normalize
from gui.document_evaluator import evaluate_document
from gui.result_formatting import inherited_styles
from gui.syntax import tokenize


def test_parses_bare_and_quoted_category_names() -> None:
    refs = parse_category_references('400 - $sum(Food) + $sum("Car payment")')
    assert [ref.label for ref in refs] == ["Food", "Car payment"]


def test_category_parser_handles_escaped_quotes_and_casefolding():
    refs = parse_category_references('$sum(" Owner\\"s\\\\ share ")')
    assert refs[0].label == 'Owner"s\\ share'


def test_malformed_category_calls_are_rejected():
    for expression in (
        "$sum()",
        '$sum("")',
        '$sum("unfinished)',
        "$sum(Food;Fuel)",
        "$sum(Food + Fuel)",
    ):
        assert not evaluate_document(expression)[0].success


def test_quoted_text_is_preserved_as_a_protected_span() -> None:
    refs = parse_category_references('$sum("Fuel, and tax")')
    assert refs[0].label == "Fuel, and tax"
    assert refs[0].start < refs[0].end


def test_non_reference_prefix_does_not_match() -> None:
    assert parse_category_references("$summary(Food)") == ()


def test_multiple_references_preserve_exact_labels_and_source_spans() -> None:
    line = '$sum(Food) + $sum(" Fuel ")'
    refs = parse_category_references(line)
    assert [(ref.label, line[ref.start : ref.end]) for ref in refs] == [
        ("Food", "$sum(Food)"),
        ("Fuel", '$sum(" Fuel ")'),
    ]


@pytest.mark.parametrize(
    "line",
    [
        '$sum("bad\\n")',
        '$sum("bad\\q")',
        '$sum("unfinished)',
        "$sum(Food",
        "$sum( )",
        "$sum(1 + Food)",
    ],
)
def test_invalid_category_reference_forms_raise(line: str) -> None:
    with pytest.raises(ValueError):
        parse_category_references(line)


def test_document_category_sum_crosses_groups_without_counting_readout() -> None:
    results = evaluate_document("Food: 82.40\nFuel: 61.15\nFood: 35\n\n$sum(food)")
    assert results[-1].success
    assert results[-1].value == 117.4


def test_category_readout_does_not_change_group_sum() -> None:
    results = evaluate_document("Food: 10\n$sum(Food)\n5\n$sum")
    assert results[-1].value == 15


def test_category_literals_are_not_rewritten_or_colored_as_math():
    literal = '$sum("Fuel, and tax")'
    assert normalize(literal) == literal
    spans = tokenize(literal)
    assert spans == [(0, len(literal), 'inline')]


def test_category_readout_inherits_matching_source_precision_across_groups():
    lines = ["Food: 82.40", "Fuel: 61,1", "Food: 35", "", "$sum(food)"]
    results = evaluate_document("\n".join(lines))
    style = inherited_styles(lines, results)[-1]
    assert style is not None
    assert style.places == 2
    assert style.sep == "."


def test_category_label_and_quoted_digits_do_not_add_mathematical_precision():
    lines = ["Food2.99: 1.0", '$sum("Food2.99")']
    results = evaluate_document("\n".join(lines))
    style = inherited_styles(lines, results)[-1]
    assert style is not None
    assert style.places == 1


def test_category_units_conflict_per_label_and_recover_after_document_edit():
    conflicted = evaluate_document("Food: 5 km\nFood: 20 min\n$sum(Food)")
    assert conflicted[-1].error == "category-unit-conflict"
    assert conflicted[2].error == "category-unit-conflict"
    recovered = evaluate_document("Food: 5 km\nFood: 500 m\n$sum(Food)")
    assert recovered[-1].success
    assert recovered[-1].value == 5500
    assert recovered[-1].unit == "m"


def test_category_readouts_do_not_count_assignments_or_subtotals():
    results = evaluate_document("Food: 10\nsummary = $sum(Food)\nFood: 5\n$sum(Food)\n$sum")
    assert results[1].value == 10
    assert results[3].value == 15
    assert results[4].value == 15


def test_multiple_category_styles_merge_in_document_order():
    lines = ["Food: 1.20", "Fuel: 2,3", '$sum(Fuel) + $sum(Food)']
    results = evaluate_document("\n".join(lines))
    style = inherited_styles(lines, results)[-1]
    assert style is not None
    assert style.sep == ","
    assert style.places == 2


@pytest.mark.parametrize(
    "readout", ["$sum(Food) + $sum", "x = $sum(Food) + $sum", "- $sum(Food)"]
)
def test_category_readout_never_replaces_the_running_total(readout: str) -> None:
    results = evaluate_document(f"Food: 10\n5\n{readout}\n$sum + 0\n\nFood: 1\n$sum(Food)")
    assert results[2].success
    assert results[3].value == 15
    assert results[-1].value == 11


def test_quoted_total_token_is_a_category_name_not_a_grand_total() -> None:
    results = evaluate_document('5 km\n\n20 min\n\n$total: 3\n$sum("$total")')
    assert results[-1].success
    assert results[-1].value == 3
