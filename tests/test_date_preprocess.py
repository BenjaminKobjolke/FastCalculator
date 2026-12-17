from datetime import date

from engine import evaluate


def test_marked_iso_date_is_preserved_and_calculated() -> None:
    result = evaluate("@2027-03-01", {}, today=date(2026, 12, 17))
    assert result.success
    assert result.calendar_date == date(2027, 3, 1)


def test_malformed_marked_date_fails() -> None:
    assert not evaluate("@2027-02-29", {}, today=date(2026, 12, 17)).success


def test_invalid_marked_date_after_a_number_is_not_dropped() -> None:
    result = evaluate("5 @2027-02-29", {}, today=date(2026, 12, 17))

    assert not result.success


def test_invalid_marked_date_after_an_expression_is_not_dropped() -> None:
    result = evaluate("5 + 3 @not-a-date", {}, today=date(2026, 12, 17))

    assert not result.success


def test_malformed_marked_date_width_does_not_match_a_valid_prefix() -> None:
    result = evaluate("@2027-03-010", {}, today=date(2026, 12, 17))

    assert not result.success


def test_marked_german_date_is_supported() -> None:
    result = evaluate("@01.03.2027", {}, today=date(2026, 12, 17))

    assert result.success
    assert result.calendar_date == date(2027, 3, 1)
