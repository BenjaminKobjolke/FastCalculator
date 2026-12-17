from datetime import date

from gui.document_evaluator import evaluate_document, pane_texts
from gui import i18n


def _render(text: str, language: str = "en") -> tuple[list, list[str]]:
    i18n.set_language(language)
    lines = text.split("\n")
    results = evaluate_document(text, today=date(2026, 12, 17))
    return results, pane_texts(lines, results, currency_hint="currency")


def test_relative_and_explicit_dates_render_in_english_and_german() -> None:
    _, en = _render("today\ntomorrow\n@2027-03-01", "en")
    _, de = _render("heute\nmorgen\n@2027-03-01", "de")

    assert en == ["Thu, 2026-12-17", "Fri, 2026-12-18", "Mon, 2027-03-01"]
    assert de == ["Do., 17.12.2026", "Fr., 18.12.2026", "Mo., 01.03.2027"]


def test_previous_can_hold_a_date_while_date_rows_do_not_enter_totals() -> None:
    results, rows = _render("trip = @2027-07-12\ntrip - today\n$prev + 2 days\n$sum\n$count")

    assert results[0].calendar_date == date(2027, 7, 12)
    assert results[2].value == 209
    assert results[3].value == 207
    assert results[4].value == 2
    assert rows[0] == "Mon, 2027-07-12"


def test_date_only_group_has_no_total_but_day_counts_are_aggregated() -> None:
    results, _ = _render("today\n\n2 days\n3 days\n\n$sum")

    assert results[1].quantity is None
    assert results[4].value == 5


def test_date_punctuation_does_not_infer_decimal_style_for_later_rows() -> None:
    _, rows = _render("@2027-03-01\n1.25 + 1")

    assert rows[1] == "2.25"


def test_date_offsets_and_calendar_day_counts_are_localized() -> None:
    _, en = _render("today + 2 weeks\n3 days")
    _, de = _render("heute + 2 Wochen\n3 Tage", "de")

    assert en == ["Thu, 2026-12-31", "3 days"]
    assert de == ["Do., 31.12.2026", "3 Tage"]
