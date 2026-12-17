"""End-to-end running lines: distance, time, pace and speed through the public engine."""

from __future__ import annotations

import math
from collections.abc import Callable

import pytest

from engine import Scope, evaluate
from engine.units import PACE
from gui.document_evaluator import evaluate_document, pane_texts


@pytest.mark.parametrize(
    ("line", "value", "kind", "unit"),
    [
        ("10 km", 10.0, "distance", "km"),
        ("400 m", 400.0, "distance", "m"),
        ("50:00 / 10 km", 300.0, "pace", "/km"),  # time ÷ distance = pace (s/km)
        ("4:30 min/km * 42.195 km", 270 * 42.195, "time", None),  # pace × dist = finish
        ("10 km / 50:00", 12.0, "speed", "km/h"),  # distance ÷ time = speed
        ("384000 km / 7 km/s", 384000 / 7, "time", None),
        ("15 m/s", 15.0, "speed", "m/s"),
        ("3 m / 0.2 s in m/s", 15.0, "speed", "m/s"),
        ("3 m / 0.2 s", 54.0, "speed", "km/h"),
        ("54 km/h to m/s", 15.0, "speed", "m/s"),
        ("1 km/s in m/s", 1000.0, "speed", "m/s"),
        ("36 km/h + 5 m/s", 15.0, "speed", "m/s"),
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
        ("12 km/h in min/km", 300.0, "pace", "/km"),
        ("5:00 /km in km/h", 12.0, "speed", "km/h"),
        ("8:00 /mi in mph", 7.5, "speed", "mph"),
        ("10 km / 50:00 in min/km", 300.0, "pace", "/km"),
        ("6:20 /km in km/h", 3600 / 380, "speed", "km/h"),
        ("0 km/h in mph", 0.0, "speed", "mph"),
        ("0:00 /km in min/mi", 0.0, "pace", "/mi"),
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
    ("line", "expected"),
    [
        ("12 km/h in min/km", "5:00 /km"),
        ("5:00 /km in km/h", "12 km/h"),
        ("8:00 /mi in mph", "7.5 mph"),
        ("10 km / 50:00 in min/km", "5:00 /km"),
        ("6:20 /km in km/h", "9.474 km/h"),
        ("12 kmh to /mi", "8:03 /mi"),
        ("12 KPH TO MIN/MI", "8:03 /mi"),
        ("7.5 mph to min/mi", "8:00 /mi"),
        ("8:00 min/mi to kph", "12.07 km/h"),
    ],
)
def test_speed_pace_conversions_render_in_document(line: str, expected: str) -> None:
    results = evaluate_document(line)
    assert results[0].success, results[0].error
    assert pane_texts([line], results, currency_hint="") == [expected]


def test_new_speed_units_render_in_document() -> None:
    lines = ["384000 km / 7 km/s", "3 m / 0.2 s in m/s", "3 m / 0.2 s", "15 m/s"]
    results = evaluate_document("\n".join(lines))
    expected = ["15:14:17", "15 m/s", "54 km/h", "15 m/s"]
    assert pane_texts(lines, results, currency_hint="") == expected


@pytest.mark.parametrize(
    "line",
    ["0 km/h in min/km", "0 mph to /mi", "0:00 /km in km/h", "0:00 /mi to mph"],
)
def test_zero_reciprocal_is_blank_and_unsuccessful(line: str) -> None:
    results = evaluate_document(line)
    assert not results[0].success
    assert results[0].quantity is None and results[0].value is None
    assert pane_texts([line], results, currency_hint="") == [""]


def test_converted_pace_variable_and_previous_result_keep_quantity_precision() -> None:
    lines = ["pace = 12 km/h in min/km", "pace", "pace in km/h", "$prev", "pace * 10 km"]
    results = evaluate_document("\n".join(lines))
    assert results[0].success and results[0].quantity is not None
    assert results[0].quantity.mag == pytest.approx(0.3)
    assert results[0].quantity.dim == PACE
    assert results[2].value == pytest.approx(12)
    assert results[4].value == pytest.approx(3000)


def test_failed_zero_reciprocal_preserves_variables_and_document_state() -> None:
    scope: Scope = {}
    assert evaluate("pace = 5:00 /km", scope).success
    assert not evaluate("pace = 0 km/h in min/km", scope).success
    assert evaluate("pace", scope).quantity is not None
    lines = ["12 km/h in min/km", "0 km/h in min/km", "5:00 /km in km/h"]
    results = evaluate_document("\n".join(lines))
    assert results[0].success and not results[1].success and results[2].success
    assert results[2].value == pytest.approx(12)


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
