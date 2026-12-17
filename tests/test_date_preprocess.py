from datetime import date

from engine import evaluate


def test_marked_iso_date_is_preserved_and_calculated() -> None:
    result = evaluate("@2027-03-01", {}, today=date(2026, 12, 17))
    assert result.success
    assert result.calendar_date == date(2027, 3, 1)


def test_malformed_marked_date_fails() -> None:
    assert not evaluate("@2027-02-29", {}, today=date(2026, 12, 17)).success
