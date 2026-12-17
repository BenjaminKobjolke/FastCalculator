from engine.category_references import parse_category_references
from engine.preprocess import normalize
from gui.document_evaluator import evaluate_document
from gui.result_formatting import inherited_styles
from gui.syntax import tokenize


def test_parses_bare_and_quoted_category_names() -> None:
    refs = parse_category_references('400 - $sum(Food) + $sum("Car payment")')
    assert [ref.label for ref in refs] == ["Food", "Car payment"]


def test_quoted_text_is_preserved_as_a_protected_span() -> None:
    refs = parse_category_references('$sum("Fuel, and tax")')
    assert refs[0].label == "Fuel, and tax"
    assert refs[0].start < refs[0].end


def test_non_reference_prefix_does_not_match() -> None:
    assert parse_category_references("$summary(Food)") == ()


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
