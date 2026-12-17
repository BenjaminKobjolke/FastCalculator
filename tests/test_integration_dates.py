"""End-to-end date expressions through evaluation and notepad rendering."""

from __future__ import annotations

from datetime import date

from engine import evaluate
from gui.document_evaluator import evaluate_document, pane_texts
from gui.i18n import set_language


def test_date_examples_evaluate_and_render_with_one_supplied_day() -> None:
    set_language("en")
    today = date(2026, 12, 17)
    lines = [
        "today + 75 days",
        "trip = @2027-07-12",
        "trip - today",
        "@2027-01-31 + 1 month",
    ]

    results = evaluate_document("\n".join(lines), today=today)

    assert [result.success for result in results] == [True, True, True, True]
    assert results[2].value == 207
    assert pane_texts(lines, results, currency_hint="") == [
        "Tue, 2027-03-02",
        "Mon, 2027-07-12",
        "207 days",
        "Sun, 2027-02-28",
    ]
    assert evaluate("@2027-03-01 - 30 days", {}, today=today).calendar_date == date(
        2027, 1, 30
    )
