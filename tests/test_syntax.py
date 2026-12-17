"""Unit tests for the Qt-free syntax tokenizer (`gui/syntax.py`)."""

from __future__ import annotations

from gui.syntax import tokenize


def _cats(line: str) -> list[tuple[str, str]]:
    """(text, category) pairs for readable assertions."""
    return [(line[start : start + length], cat) for start, length, cat in tokenize(line)]


def test_number_operator_number() -> None:
    assert _cats("5 mal 5") == [("5", "number"), ("mal", "operator"), ("5", "number")]


def test_decimals_and_percent() -> None:
    assert _cats("100,00 + 19%") == [
        ("100,00", "number"),
        ("+", "operator"),
        ("19%", "number"),
    ]


def test_percent_phrase_words_are_operators_only_after_percent() -> None:
    assert _cats("20% of 50") == [
        ("20%", "number"),
        ("of", "operator"),
        ("50", "number"),
    ]
    assert _cats("of 50") == [("of", "variable"), ("50", "number")]


def test_reverse_percent_connectives_color_only_in_phrase_context() -> None:
    assert _cats("20% off what is 1000") == [
        ("20%", "number"), ("off", "operator"), ("what", "operator"),
        ("is", "operator"), ("1000", "number"),
    ]
    assert _cats("20% Rabatt auf was ist 1000") == [
        ("20%", "number"), ("Rabatt", "operator"), ("auf", "operator"),
        ("was", "operator"), ("ist", "operator"), ("1000", "number"),
    ]
    assert _cats("what is Rabatt auf was ist") == [
        ("what", "variable"), ("is", "variable"), ("Rabatt", "variable"),
        ("auf", "variable"), ("was", "variable"), ("ist", "variable"),
    ]


def test_assignment() -> None:
    assert _cats("price = 20") == [
        ("price", "variable"),
        ("=", "operator"),
        ("20", "number"),
    ]


def test_function_and_constant() -> None:
    assert _cats("sqrt(16) + pi") == [
        ("sqrt", "function"),
        ("16", "number"),
        ("+", "operator"),
        ("pi", "function"),
    ]


def test_variable_with_word_operator() -> None:
    assert _cats("x hoch 2") == [
        ("x", "variable"),
        ("hoch", "operator"),
        ("2", "number"),
    ]


def test_multiword_operator_is_one_token() -> None:
    # Longest-first: "divided by" wins over "over"/"by".
    assert _cats("10 divided by 2") == [
        ("10", "number"),
        ("divided by", "operator"),
        ("2", "number"),
    ]


def test_command_line_has_no_tokens() -> None:
    assert tokenize("/clear") == []


def test_word_operator_is_case_insensitive() -> None:
    assert _cats("5 MAL 5") == [("5", "number"), ("MAL", "operator"), ("5", "number")]


def test_identifier_containing_operator_word_stays_variable() -> None:
    # "plusval" must not match the "plus" word operator (\b anchors).
    assert _cats("plusval") == [("plusval", "variable")]


def test_dollar_variable_is_one_inline_token() -> None:
    # "$sum" is a single `inline` span, not "$" + a plain `variable` "sum".
    assert _cats("$sum") == [("$sum", "inline")]


def test_dollar_variable_in_expression() -> None:
    assert _cats("$sum - 5%") == [
        ("$sum", "inline"),
        ("-", "operator"),
        ("5%", "number"),
    ]


def test_prev_and_avg_are_inline_variables() -> None:
    assert _cats("$prev + $avg") == [
        ("$prev", "inline"),
        ("+", "operator"),
        ("$avg", "inline"),
    ]


def test_comparison_symbols_are_operators() -> None:
    assert _cats("5 < 3") == [("5", "number"), ("<", "operator"), ("3", "number")]
    assert _cats("5 != 3") == [
        ("5", "number"),
        ("!", "operator"),
        ("=", "operator"),
        ("3", "number"),
    ]


def test_comparison_words_are_operators() -> None:
    assert _cats("5 equals 5") == [("5", "number"), ("equals", "operator"), ("5", "number")]
    assert _cats("5 ist gleich 5") == [
        ("5", "number"),
        ("ist gleich", "operator"),
        ("5", "number"),
    ]


def test_grouped_number_is_one_token() -> None:
    assert _cats("34.234,89 + 19%") == [
        ("34.234,89", "number"),
        ("+", "operator"),
        ("19%", "number"),
    ]


def test_radix_literals_are_number_tokens() -> None:
    assert _cats("0xFF + 0b1010 + 0o17") == [
        ("0xFF", "number"),
        ("+", "operator"),
        ("0b1010", "number"),
        ("+", "operator"),
        ("0o17", "number"),
    ]


def test_mass_units_are_recognized_names() -> None:
    assert _cats("5 kg + 500 g") == [
        ("5", "number"),
        ("kg", "function"),
        ("+", "operator"),
        ("500", "number"),
        ("g", "function"),
    ]


def test_new_canonical_length_units_are_recognized_names() -> None:
    assert _cats("186 cm + 2 inch + 1 ft + 1 mm") == [
        ("186", "number"), ("cm", "function"), ("+", "operator"),
        ("2", "number"), ("inch", "function"), ("+", "operator"),
        ("1", "number"), ("ft", "function"), ("+", "operator"),
        ("1", "number"), ("mm", "function"),
    ]


def test_marked_iso_and_german_dates_are_single_number_tokens() -> None:
    assert _cats("@2027-03-01") == [("@2027-03-01", "number")]
    assert _cats("@01.03.2027") == [("@01.03.2027", "number")]


def test_relative_date_words_and_calendar_units_are_recognized_names() -> None:
    assert _cats("today + 2 weeks + 1 month") == [
        ("today", "function"),
        ("+", "operator"),
        ("2", "number"),
        ("weeks", "function"),
        ("+", "operator"),
        ("1", "number"),
        ("month", "function"),
    ]
    assert _cats("heute + 3 Tagen") == [
        ("heute", "function"),
        ("+", "operator"),
        ("3", "number"),
        ("Tagen", "function"),
    ]
