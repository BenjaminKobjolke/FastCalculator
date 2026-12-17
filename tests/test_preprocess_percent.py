"""Percent phrases and percent words rewritten by normalize()."""

from engine.preprocess import normalize


def test_percent_phrases_rewrite_to_arithmetic() -> None:
    assert normalize("20% of 50") == "(_pct(20) * (50))"
    assert normalize("5% on 30") == "((30) * (1 + _pct(5)))"
    assert normalize("6% off 40") == "((40) * (1 - _pct(6)))"
    assert normalize("50 as % of 200") == "(100 * (50) / (200))"
    assert normalize("50 as a % of 200") == "(100 * (50) / (200))"
    assert normalize("20% von 50") == "(_pct(20) * (50))"


def test_percent_phrases_preserve_decimals_labels_and_existing_percent_syntax() -> None:
    assert normalize("20,5% of 3,5") == "(_pct(20.5) * (3.5))"
    assert normalize("Tax: 20% of 50") == "Tax: (_pct(20) * (50))"
    assert normalize("100 + 19%") == "100 + _pct(19)"
    assert normalize("10 % 3") == "10 % 3"


def test_percent_word_after_number_means_percent_sign() -> None:
    assert normalize("100 + 10 percent") == normalize("100 + 10%")
    assert normalize("10 Prozent von 50") == normalize("10% von 50")
    assert normalize("percent * 2") == "percent * 2"
