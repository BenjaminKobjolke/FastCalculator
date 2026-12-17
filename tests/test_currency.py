"""Currency unit and document behavior without GUI or network access."""

import pytest

from engine import evaluate
from engine.currency import CURRENCY_SYMBOLS, currency_scope
from engine.errors import CURRENCY_UNAVAILABLE
from engine.preprocess import normalize
from engine.units import MONEY, UNITS, Quantity, render
from gui.document_evaluator import evaluate_document, pane_texts


def test_currency_scope_converts_rate_to_euro_based_quantity() -> None:
    scope = currency_scope({"USD": 1.25, "GBP": 0.8})
    usd = scope["_cur_usd"]
    gbp = scope["_cur_gbp"]

    assert usd.dim == MONEY and usd.mag == pytest.approx(0.8)
    assert gbp.dim == MONEY and gbp.mag == pytest.approx(1.25)
    rendered = render(usd)
    assert rendered[0] == pytest.approx(1)
    assert rendered[1:] == ("money", "$")


def test_static_euro_and_currency_conversion() -> None:
    result = evaluate("100 usd in eur", currency_scope({"USD": 1.25}))

    assert result.success
    assert result.quantity == Quantity(80, MONEY, UNITS["eur"])
    assert result.unit == "€"


def test_unavailable_currency_has_specific_failure() -> None:
    result = evaluate("50 usd", {})

    assert not result.success
    assert result.error == CURRENCY_UNAVAILABLE


def test_unknown_name_keeps_ordinary_error() -> None:
    result = evaluate("imaginary + 50", {})

    assert not result.success
    assert result.error == "unknown name: imaginary"


def test_document_currency_conversions_totals_and_disabled_rates() -> None:
    rates = {"USD": 1.25}
    results = evaluate_document("100 usd in eur\n20 eur\n$sum", rates)

    assert [result.value for result in results] == pytest.approx([80, 20, 100])
    assert results[2].unit == "€"

    disabled = evaluate_document("100 usd in eur", {})[0]
    assert not disabled.success and disabled.error == CURRENCY_UNAVAILABLE


def test_pane_texts_maps_unavailable_currency_to_supplied_hint() -> None:
    lines = ["50 usd in eur", "unknown + 50"]
    results = evaluate_document("\n".join(lines), {})

    assert pane_texts(lines, results, currency_hint="currency off: /currency-rates on") == [
        "currency off: /currency-rates on",
        "",
    ]


def test_pane_texts_formats_successful_results() -> None:
    lines = ["20 eur", "50 usd"]
    results = evaluate_document("\n".join(lines), {"USD": 1.25})

    assert pane_texts(lines, results, currency_hint="no rate yet") == ["20 €", "50 $"]


def test_disabled_currency_does_not_reuse_a_supplied_cached_rate() -> None:
    # The caller passes no rates when the feature is disabled, even if it has a cache.
    result = evaluate_document("5 usd in eur", {})[0]

    assert not result.success and result.error == CURRENCY_UNAVAILABLE


def test_currency_scope_rejects_nonpositive_rates() -> None:
    with pytest.raises(ValueError):
        currency_scope({"USD": 0})


def test_currency_suffixes_and_conversion_targets_are_rewritten() -> None:
    assert normalize("50 usd") == "(50 * _cur_usd)"
    assert normalize("50 $") == "(50 * _cur_usd)"
    assert normalize("50 eur in usd") == "_to((50 * eur), _cur_usd)"
    assert normalize("$sum + 20 eur") == "_inline_sum + (20 * eur)"


def test_currency_symbol_rewrites_prefix_amounts_without_rewriting_inline_variables() -> None:
    assert normalize("$sum") == "_inline_sum"
    assert normalize("$20") == "(20 * _cur_usd)"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Rent: 900 $\nFood: 350.50 $\n", ["900 $", "350.50 $", "1250.50 $"]),
        ("100 $\n$sum + $5", ["100 $", "105 $"]),
        ("$10\n$20\n$avg", ["10 $", "20 $", "15 $"]),
        ("100 usd in usd\n$300 / $100\n$900 == 900 $", ["100 $", "3", "true"]),
        ("50 € + 20 usd", ["currency off: /currency-rates on"]),
        ("100 usd in eur", ["currency off: /currency-rates on"]),
        ("$900 / 100 €", ["currency off: /currency-rates on"]),
        ("900 $ == 900 €", ["currency off: /currency-rates on"]),
        (
            "(900 $ / 5 kg) * 2 kg + 20 €",
            ["currency off: /currency-rates on"],
        ),
    ],
)
def test_rate_free_currency_document_inputs(line: str, expected: list[str]) -> None:
    lines = line.split("\n")
    results = evaluate_document(line)

    assert pane_texts(lines, results, currency_hint="currency off: /currency-rates on") == expected


def test_mixed_currency_group_totals_and_statistics_show_hint() -> None:
    lines = [
        "50 €",
        "20 $",
        "$sum",
        "$avg",
        "$min",
        "$max",
        "$median",
        "$stdev",
        "$count",
        "- 10 $",
        "",
    ]
    results = evaluate_document("\n".join(lines))

    assert pane_texts(lines, results, currency_hint="rate needed") == [
        "50 €",
        "20 $",
        "rate needed",
        "rate needed",
        "rate needed",
        "rate needed",
        "rate needed",
        "rate needed",
        "2",
        "rate needed",
        "rate needed",
    ]


@pytest.mark.parametrize(
    ("code", "symbol"),
    list(CURRENCY_SYMBOLS.items()),
)
def test_each_currency_adds_without_a_rate(code: str, symbol: str) -> None:
    # Currency words use the same suffix syntax as their displayed symbol.
    result = evaluate_document(f"2 {code.lower()} + 3 {code.lower()}", {})[0]

    assert result.success, result.error
    assert result.value == pytest.approx(5)
    assert result.unit == symbol


def test_only_conversions_between_rates_require_downloads() -> None:
    lines = ["2 hrk + 3 hrk", "2 hrk in eur", "50 €", "20 $"]
    results = evaluate_document("\n".join(lines), {"USD": 1.25})

    assert pane_texts(lines, results, currency_hint="rate needed") == [
        "5 HRK",
        "rate needed",
        "50 €",
        "20 $",
    ]

    mixed = evaluate_document("50 €\n20 $\n", {"USD": 1.25})
    assert pane_texts(["50 €", "20 $", ""], mixed, currency_hint="") == [
        "50 €",
        "20 $",
        "82.5 $",
    ]


@pytest.mark.parametrize("line", ["A$900", "$900 cad", "$9.5 cad", "$ 900", "$foo"])
def test_invalid_or_ambiguous_dollar_prefixes_stay_invalid(line: str) -> None:
    result = evaluate(line, currency_scope({}))

    assert not result.success


@pytest.mark.parametrize(
    ("prefix", "suffix"),
    [
        ("$900", "900 $"),
        ("£20", "20 £"),
        ("€20,50", "20,50 €"),
        ("¥500", "500 ¥"),
        ("$1,250.50", "1,250.50 $"),
        ("10% of $200", "10% of 200 $"),
    ],
)
def test_currency_prefix_normalizes_like_suffix(prefix: str, suffix: str) -> None:
    assert normalize(prefix) == normalize(suffix)


def test_currency_prefix_and_inline_variable_are_distinguished() -> None:
    assert normalize("$20") == "(20 * _cur_usd)"
    assert normalize("$sum + $prev") == "_inline_sum + _inline_prev"


@pytest.mark.parametrize("line", ["A$900", "$900 cad", "$9.5 cad", "$ 900", "$foo"])
def test_invalid_or_ambiguous_currency_prefix_stays_invalid(line: str) -> None:
    assert not evaluate(line, currency_scope({})).success
