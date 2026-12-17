from gui.document_evaluator import evaluate_document, pane_texts
from gui.result_formatting import inherited_styles


def test_category_readout_uses_common_display_label_and_inherited_style() -> None:
    lines = ["Food: 2.50 apples", "Food: 1.5 apples", "$sum(Food)"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)
    texts = pane_texts(lines, results, currency_hint="currency", category_hint="category")

    assert results[-1].unit == "apples"
    assert texts[-1] == "4.00 apples"
    assert styles[-1] is not None and styles[-1].places == 2


def test_category_readout_omits_disagreeing_display_labels() -> None:
    results = evaluate_document("Food: 2 apples\nFood: 3 oranges\n$sum(Food)")
    assert results[-1].unit is None
