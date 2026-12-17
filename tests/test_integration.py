"""End-to-end lines through the public engine, mirroring the plan's table."""

from __future__ import annotations

import math
from collections.abc import Callable

import pytest

from engine import Scope, evaluate
from gui.commands import build_copy_text, last_result_text
from gui.document_evaluator import evaluate_document, pane_texts


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("3,5 + 1,5", 5.0),
        ("5 mal 5", 25.0),
        ("sqrt(16)", 4.0),
        ("sin(0)", 0.0),
        ("10 divided by 2", 5.0),
        ("2 to the power of 10", 1024.0),
        ("min(3;9;1)", 1.0),
        ("Price: 5 + 5", 10.0),
        ("Tax: 100 * 1,19", 119.0),
        ("5 + 5 apples", 10.0),
        ("5 kg + 5 kg", 10.0),
    ],
)
def test_lines_produce_expected_values(line: str, expected: float) -> None:
    r = evaluate(line, {})
    assert r.success, r.error
    assert r.value is not None
    assert math.isclose(r.value, expected)


@pytest.mark.parametrize(
    ("line", "value", "kind", "unit"),
    [
        ("10 km", 10.0, "distance", "km"),
        ("400 m", 400.0, "distance", "m"),
        ("50:00 / 10 km", 300.0, "pace", "/km"),  # time ÷ distance = pace (s/km)
        ("4:30 min/km * 42.195 km", 270 * 42.195, "time", None),  # pace × dist = finish
        ("10 km / 50:00", 12.0, "speed", "km/h"),  # distance ÷ time = speed
        ("5 mi + 3 km", (5 * 1609.344 + 3000) / 1000, "distance", "km"),
        ("10 km in mi", 10000 / 1609.344, "distance", "mi"),
        ("186 cm in feet", 6.102362204724409, "distance", "ft"),
        ("150 cm in ft", 4.921259842519685, "distance", "ft"),
        ("50 cm in inches", 19.68503937007874, "distance", "inch"),
        ("6 ft in cm", 182.88, "distance", "cm"),
        ("5 ft + 30 cm", 182.4, "distance", "cm"),
        ("30 cm + 5 ft", 5.984251968503937, "distance", "ft"),
        ("1 inch in mm", 25.4, "distance", "mm"),
        ("2,54 cm in inches", 1.0, "distance", "inch"),
        ("5:00 /km in min/mi", 300 * 1.609344, "pace", "/mi"),
        ("12 km/h in mph", 12 / 1.609344, "speed", "mph"),
        ("1:23:45", 5025.0, "time", None),
        ("30 min", 1800.0, "time", None),
        ("1 h 30 min", 5400.0, "time", None),
        ("3:22 * 42 km", 202 * 42, "time", None),  # duration x distance-count = time
        ("3:22 * 42", 202 * 42, "time", None),
    ],
)
def test_running_lines(line: str, value: float, kind: str, unit: str | None) -> None:
    r = evaluate(line, {})
    assert r.success, r.error
    assert r.value is not None and math.isclose(r.value, value)
    assert r.kind == kind
    assert r.unit == unit


@pytest.mark.parametrize(
    ("line", "value", "kind", "unit"),
    [
        ("5:00 /km * 42.195 km", 12658.5, "time", None),
        ("42.195 km * 5:00 /km", 12658.5, "time", None),
        ("45:00 / 5:00 /km", 9, "distance", "km"),
        ("42.195 km * 4:30 min/km", 11392.65, "time", None),
        ("10 mi * 8:00 /mi", 4800, "time", None),
        ("8:00 min/mi * 10 mi", 4800, "time", None),
        ("45:00 / 5:00 /km * 2", 18, "distance", "km"),
    ],
)
def test_pace_literals_bind_as_single_values(
    line: str, value: float, kind: str, unit: str | None
) -> None:
    result = evaluate(line, {})
    assert result.success, result.error
    assert result.value == pytest.approx(value)
    assert result.kind == kind and result.unit == unit


# `per_km` is the typed pace in seconds per kilometre.
@pytest.mark.parametrize(
    ("pace", "per_km"),
    [
        ("5:00 /km", 300),
        ("4:30 min/km", 270),
        ("8:00 /mi", 480 / 1.609344),
        ("8:00 min/mi", 480 / 1.609344),
    ],
)
@pytest.mark.parametrize(
    ("template", "expected", "kind", "unit"),
    [
        ("{}", lambda per_km: per_km, "pace", "/km"),
        ("({})", lambda per_km: per_km, "pace", "/km"),
        ("{} * 10 km", lambda per_km: per_km * 10, "time", None),
        ("10 km * {}", lambda per_km: per_km * 10, "time", None),
        ("10 km * ({})", lambda per_km: per_km * 10, "time", None),
        ("{} * 2", lambda per_km: per_km * 2, "pace", "/km"),
        ("2 * {}", lambda per_km: per_km * 2, "pace", "/km"),
        ("{} / 2", lambda per_km: per_km / 2, "pace", "/km"),
        ("45:00 / {}", lambda per_km: 2700 / per_km, "distance", "km"),
        ("45:00 / ({})", lambda per_km: 2700 / per_km, "distance", "km"),
        ("{} + 0:30 /km", lambda per_km: per_km + 30, "pace", "/km"),
        ("0:30 /km + {}", lambda per_km: per_km + 30, "pace", "/km"),
        ("{} - 0:30 /km", lambda per_km: per_km - 30, "pace", "/km"),
        ("10:00 /km - {}", lambda per_km: 600 - per_km, "pace", "/km"),
        ("45:00 / {} * 2", lambda per_km: 5400 / per_km, "distance", "km"),
        ("1:00 + 10 km * {}", lambda per_km: 60 + per_km * 10, "time", None),
    ],
)
def test_every_pace_spelling_binds_in_every_operator_context(
    pace: str,
    per_km: float,
    template: str,
    expected: Callable[[float], float],
    kind: str,
    unit: str | None,
) -> None:
    result = evaluate(template.format(pace), {})
    assert result.success, result.error
    expected_unit = (
        unit
        if "/km" in template
        else "/mi" if kind == "pace" and "/mi" in pace else unit
    )
    expected_value = expected(per_km)
    if kind == "pace":
        assert result.quantity is not None
        assert result.quantity.mag == pytest.approx(expected_value / 1000)
    else:
        assert result.value == pytest.approx(expected_value)
    assert result.kind == kind
    if kind != "pace":
        assert result.unit == expected_unit


def test_pace_precedence_renders_in_document_panes() -> None:
    lines = ["marathon = 42.195 km", "marathon * 5:00 /km", "45:00 / 5:00 /km"]
    results = evaluate_document("\n".join(lines))
    assert pane_texts(lines, results, currency_hint="") == ["42.2 km", "3:30:58", "9 km"]


def test_running_adjustments_and_negative_split_render_in_document() -> None:
    lines = ["24:30 - 25:10", "5:00 /km + 0:10", "8:00 /mi + 45 s"]
    results = evaluate_document("\n".join(lines))
    assert pane_texts(lines, results, currency_hint="") == [
        "-0:40", "5:10 /km", "8:45 /mi"
    ]


def test_pace_literal_forms_keep_boundaries_and_security() -> None:
    assert evaluate("1:02:03 /KM", {}).value == 3723
    assert evaluate("4:30 MIN/MI", {}).kind == "pace"
    assert evaluate("Run: 5:00 /km", {}).kind == "pace"
    scope: Scope = {}
    assert evaluate("pace = 5:00 /km", scope).success
    assert evaluate("pace * 10 km", scope).kind == "time"
    assert not evaluate("5:00 /km.__class__", {}).success
    assert not evaluate("5:00 /km(1)", {}).success
    assert not evaluate("5:00 /k", {}).success
    assert evaluate("45:00 / 5:00 / km", {}).kind != "distance"


def test_mass_units_are_physical_quantities() -> None:
    r = evaluate("5 kg + 5 kg", {})
    assert r.value == 10 and r.kind == "mass" and r.unit == "kg"


def test_trailing_currency_symbol_is_a_label() -> None:
    r = evaluate("4.992,00 € + 1.248,00 € + 1.170,00 € + 260,00 €", {})
    assert r.value == 7670 and r.kind == "money" and r.unit == "€"
    assert evaluate("100 $", {}).error == "currency unavailable"
    # a stray inline variable in operand position is still rejected
    assert not evaluate("2 + $foo", {}).success


def test_pasted_invoice_lines_ignore_trailing_comment() -> None:
    lines = [
        "Kosten: 1.248,00 Euro (netto)",
        "Kosten: 1.248,00 Euro (netto)",
        "Kosten: 1.248,00 Euro (netto)",
        "Kosten: 2.496,00 Euro (netto)",
        "Kosten: 624,00 Euro (netto)",
        "Kosten: 120,00 Euro (netto)",
        "$sum",
    ]
    results = evaluate_document("\n".join(lines))

    assert [r.value for r in results] == [1248, 1248, 1248, 2496, 624, 120, 6984]
    assert all(r.kind == "money" and r.unit == "€" for r in results)


@pytest.mark.parametrize("line", ["Kosten: 1.248,00 Euro (19% MwSt)", "1.248,00 € (inkl. MwSt)"])
def test_trailing_comment_with_percent_or_dot(line: str) -> None:
    r = evaluate(line, {})
    assert r.value == 1248 and r.kind == "money" and r.unit == "€"


def test_mixed_feature_document_with_injected_currency_rates() -> None:
    results = evaluate_document(
        "10\n20\n$avg\n$prev + 5\n\n20% of 50\n0xFF\n5 lb in kg\n100 usd in eur",
        {"USD": 1.25},
    )

    assert [result.value for result in results[:4]] == [10, 20, 15, 20]
    assert results[5].value == 10
    assert results[6].value == 255
    assert results[7].kind == "mass" and results[7].unit == "kg"
    assert results[7].value == pytest.approx(2.26796, rel=1e-4)
    assert results[8].kind == "money" and results[8].unit == "€"
    assert results[8].value == pytest.approx(80)


def test_reverse_percent_document_scope_currency_and_decimal_formatting() -> None:
    text = (
        "amount = 87,5\nbase = 12,5% off what is amount\n"
        "20% off what is 1000 eur\n20% von was ist 50 km"
    )
    results = evaluate_document(text, {"EUR": 1.0})
    assert results[1].success and results[1].value == pytest.approx(100)
    assert results[2].success and results[2].kind == "money"
    assert results[2].value == pytest.approx(1250)
    assert results[3].success and results[3].unit == "km"
    assert results[3].value == pytest.approx(250)
    assert pane_texts(text.splitlines(), results, currency_hint="")[1:] == [
        "100,0",
        "1250 €",
        "250 km",
    ]


def test_mixed_feature_currency_without_rates_shows_hint() -> None:
    lines = ["5 usd in eur"]
    results = evaluate_document("\n".join(lines))

    assert not results[0].success
    assert pane_texts(lines, results, currency_hint="currency off: /currency-rates on") == [
        "currency off: /currency-rates on"
    ]


def test_percent_ratio_pane_and_clipboard_use_the_same_display() -> None:
    lines = ["50 as % of 200"]
    results = evaluate_document(lines[0])

    assert pane_texts(lines, results, currency_hint="") == ["25%"]
    assert last_result_text(lines, results) == "25%"
    assert build_copy_text(lines, results) == "50 as % of 200 = 25%"


def test_percent_output_document_and_variables_render_together() -> None:
    lines = ["0.25 in %", "3/8 in %", "x = 1,19 in %", "x * 2"]
    results = evaluate_document("\n".join(lines))

    assert pane_texts(lines, results, currency_hint="") == [
        "25%", "37.5%", "119%", "2.38"
    ]


def test_percent_ratio_assignment_does_not_change_money_total_or_reuse() -> None:
    results = evaluate_document(
        "100 eur\n200 eur\nratio = 50 as % of 200\n$sum\n\nratio * 2"
    )

    assert results[2].value == 25
    assert results[3].value == 300
    assert results[3].unit == "€"
    assert results[5].value == 50


def test_assignment_group_total_is_hidden_but_number_group_total_remains() -> None:
    assignment_text = "rent = 1350\nshare = rent / 3\nshare + 45\n"
    assignment_lines = assignment_text.split("\n")
    assignment_results = evaluate_document(assignment_text)
    assert pane_texts(assignment_lines, assignment_results, currency_hint="")[3] == ""

    number_text = "10\n20\n"
    number_lines = number_text.split("\n")
    number_results = evaluate_document(number_text)
    assert pane_texts(number_lines, number_results, currency_hint="")[2] == "30"


@pytest.mark.parametrize(
    ("separator", "expected"),
    [
        (".", ["82.40", "95.10", "77.25", "101.65", "89.10", "356.40"]),
        (",", ["82,40", "95,10", "77,25", "101,65", "89,10", "356,40"]),
    ],
)
def test_weekly_average_does_not_inflate_rendered_group_total(
    separator: str, expected: list[str]
) -> None:
    lines = [
        f"First week: 82{separator}40",
        f"Second week: 95{separator}10",
        f"Third week: 77{separator}25",
        f"Fourth week: 101{separator}65",
        "Average week: $avg",
        "",
    ]
    results = evaluate_document("\n".join(lines))

    assert pane_texts(lines, results, currency_hint="") == expected


@pytest.mark.parametrize(
    "line",
    ["0x__import__", "20% of __import__('os')", "5 usd in __class__"],
)
def test_mixed_feature_inputs_reject_python_introspection(line: str) -> None:
    result = evaluate(line, {})

    assert not result.success


def test_incompatible_units_error() -> None:
    r = evaluate("10 km + 5 min", {})
    assert not r.success and r.error == "incompatible units"
    assert not evaluate("1 cm + 1 min", {}).success
    assert not evaluate("1 ft + 1 kg", {}).success
    assert evaluate("1 ft == 12 inches", {}).text == "true"


def test_lengths_keep_units_through_variables_and_group_totals() -> None:
    scope: Scope = {}
    assert evaluate("height = 186 cm", scope).success
    converted = evaluate("height in ft", scope)
    assert converted.success and converted.unit == "ft"
    results = evaluate_document("5 ft\n30 cm\n$sum")
    assert results[-1].kind == "distance" and results[-1].unit == "cm"
    assert results[-1].value == pytest.approx(182.4)


@pytest.mark.parametrize(
    ("line", "value", "unit"),
    [
        ("100 cm in m", 1.0, "m"),
        ("1000 mm in m", 1.0, "m"),
        ("-2.5 ft in cm", -76.2, "cm"),
        ("1,5 centimetres in millimetres", 15.0, "mm"),
        ("2 meters in feet", 6.561679790026246, "ft"),
        ("1 foot in inches", 12.0, "inch"),
    ],
)
def test_length_aliases_and_fractional_conversions(line: str, value: float, unit: str) -> None:
    result = evaluate(line, {})
    assert result.success, result.error
    assert result.kind == "distance" and result.unit == unit
    assert result.value == pytest.approx(value)


@pytest.mark.parametrize("line", ["1 cm.__class__", "cm(1)"])
def test_new_unit_names_do_not_expand_expression_security(line: str) -> None:
    assert not evaluate(line, {}).success


def test_distance_variable_roundtrips() -> None:
    scope: Scope = {}
    assert evaluate("d = 10 km", scope).success
    r = evaluate("d in mi", scope)  # variable keeps its unit through scope
    assert r.kind == "distance" and r.unit == "mi"
    assert r.value is not None and math.isclose(r.value, 10000 / 1609.344)


def test_variable_workflow() -> None:
    scope: Scope = {}
    assert evaluate("x = 10", scope).success
    r = evaluate("x hoch 2", scope)
    assert r.value == 100


def test_division_by_zero_message() -> None:
    r = evaluate("10 divided by 0", {})
    assert not r.success
    assert r.error == "division by zero"


def test_german_and_english_mix() -> None:
    scope: Scope = {}
    evaluate("preis = 20", scope)
    r = evaluate("preis minus 5 mal 2", scope)  # 20 - (5*2) = 10
    assert r.value == 10
