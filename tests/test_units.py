"""Unit tests for the Quantity value type and its dimensional algebra."""

from __future__ import annotations

import ast
import math

import pytest

from engine.comparison import compare
from engine.errors import IncompatibleUnitsError, UnsafeExpressionError
from engine.units import (
    DIMLESS,
    LENGTH,
    MASS,
    MONEY,
    PACE,
    SPEED,
    TIME,
    UNITS,
    Quantity,
    apply_binop,
    convert,
    dimensionless,
    render,
    require_number,
    unit_quantity,
)


def test_dimensionless_equals_plain_number() -> None:
    assert dimensionless(10) == 10
    assert dimensionless(2.5) == 2.5
    # A dimensioned quantity is never equal to a bare number, even same magnitude.
    assert unit_quantity(UNITS["km"]) != 1000


def test_unit_quantity_is_canonical() -> None:
    km = unit_quantity(UNITS["km"])
    assert km.mag == 1000.0 and km.dim == LENGTH
    mi = unit_quantity(UNITS["mi"])
    assert mi.dim == LENGTH and math.isclose(mi.mag, 1609.344)


@pytest.mark.parametrize(
    "name,factor", [("cm", 0.01), ("mm", 0.001), ("inch", 0.0254), ("ft", 0.3048)]
)
def test_new_length_units_are_canonical_and_renderable(name: str, factor: float) -> None:
    q = unit_quantity(UNITS[name])
    assert q.dim == LENGTH and math.isclose(q.mag, factor)
    assert render(q) == (1.0, "distance", UNITS[name].name)


def test_mass_units_are_canonical_and_render_in_kilograms() -> None:
    grams = unit_quantity(UNITS["g"])
    pounds = unit_quantity(UNITS["lb"])
    assert grams.dim == MASS and math.isclose(grams.mag, 0.001)
    assert pounds.dim == MASS and math.isclose(pounds.mag, 0.45359237)
    assert render(Quantity(5.0, MASS)) == (5.0, "mass", "kg")


def test_euro_is_a_static_money_unit() -> None:
    euro = unit_quantity(UNITS["eur"])
    assert euro.dim == MONEY and euro.mag == 1
    assert convert(euro, euro) == euro


def test_multiply_number_by_unit_keeps_unit() -> None:
    q = apply_binop(ast.Mult, dimensionless(10), unit_quantity(UNITS["km"]))
    assert q.dim == LENGTH and q.mag == 10000.0
    assert q.unit is UNITS["km"]


def test_add_requires_same_dimension() -> None:
    a = apply_binop(ast.Mult, dimensionless(5), unit_quantity(UNITS["mi"]))
    b = apply_binop(ast.Mult, dimensionless(3), unit_quantity(UNITS["km"]))
    s = apply_binop(ast.Add, a, b)  # 5 mi + 3 km
    assert s.dim == LENGTH
    assert math.isclose(s.mag, 5 * 1609.344 + 3000)
    assert s.unit is UNITS["km"]  # right operand's unit wins the display


def test_add_incompatible_dimensions_raises() -> None:
    length = unit_quantity(UNITS["km"])
    time = unit_quantity(UNITS["min"])
    with pytest.raises(IncompatibleUnitsError):
        apply_binop(ast.Add, length, time)


def test_time_over_distance_is_pace() -> None:
    time = Quantity(3000.0, TIME)  # 50:00
    dist = apply_binop(ast.Mult, dimensionless(10), unit_quantity(UNITS["km"]))
    pace = apply_binop(ast.Div, time, dist)
    assert pace.dim == PACE
    value, kind, unit = render(pace)
    assert kind == "pace" and unit == "/km"
    assert math.isclose(value, 300.0)  # 300 s/km == 5:00 /km


def test_pace_arithmetic_keeps_distance_preference_and_accepts_durations() -> None:
    km = apply_binop(ast.Div, Quantity(300, TIME), unit_quantity(UNITS["km"]))
    mi = apply_binop(ast.Div, Quantity(480, TIME), unit_quantity(UNITS["mi"]))
    assert km.unit == UNITS["_pace_km"]
    assert mi.unit == UNITS["_pace_mi"]
    assert apply_binop(ast.Add, km, Quantity(10, TIME)).mag == 0.31
    assert apply_binop(ast.Add, Quantity(10, TIME), mi).unit == mi.unit
    assert math.isclose(apply_binop(ast.Add, mi, Quantity(45, TIME)).mag, 525 / 1609.344)
    faster = apply_binop(ast.Sub, mi, Quantity(45, TIME))
    assert math.isclose(faster.mag, 435 / 1609.344) and faster.unit == mi.unit
    with pytest.raises(IncompatibleUnitsError):
        apply_binop(ast.Sub, Quantity(10, TIME), km)
    with pytest.raises(IncompatibleUnitsError):
        apply_binop(ast.Add, km, dimensionless(10))


def test_distance_over_time_is_speed() -> None:
    dist = apply_binop(ast.Mult, dimensionless(10), unit_quantity(UNITS["km"]))
    time = Quantity(3000.0, TIME)
    speed = apply_binop(ast.Div, dist, time)
    assert speed.dim == SPEED
    value, kind, unit = render(speed)
    assert kind == "speed" and unit == "km/h"
    assert math.isclose(value, 12.0)


@pytest.mark.parametrize(
    ("name", "factor", "label"),
    [("_speed_m_s", 1.0, "m/s"), ("_speed_km_s", 1000.0, "km/s")],
)
def test_new_speed_units_are_canonical_and_renderable(
    name: str, factor: float, label: str
) -> None:
    unit = UNITS[name]
    q = unit_quantity(unit)
    assert unit.factor == factor and unit.name == label and unit.dim == SPEED
    assert render(q) == (1.0, "speed", label)


def test_pace_times_distance_is_time() -> None:
    pace = Quantity(0.27, PACE)  # 4:30 /km == 270 s/km == 0.27 s/m
    dist = apply_binop(ast.Mult, dimensionless(42.195), unit_quantity(UNITS["km"]))
    finish = apply_binop(ast.Mult, pace, dist)
    assert finish.dim == TIME
    value, kind, _ = render(finish)
    assert kind == "time"
    assert math.isclose(value, 0.27 * 42195)


def test_time_times_distance_is_scaled_time() -> None:
    t = Quantity(202.0, TIME)  # 3:22
    d = apply_binop(ast.Mult, dimensionless(42), unit_quantity(UNITS["km"]))
    result = apply_binop(ast.Mult, t, d)
    assert result.dim == TIME
    assert math.isclose(result.mag, 202 * 42)
    # order-independent
    assert apply_binop(ast.Mult, d, t).mag == result.mag
    # distance unit is just the count: mi gives the same as km here
    d_mi = apply_binop(ast.Mult, dimensionless(42), unit_quantity(UNITS["mi"]))
    assert math.isclose(apply_binop(ast.Mult, t, d_mi).mag, 202 * 42)


def test_percent_add_on_number() -> None:
    pct = Quantity(0.19, DIMLESS, percent=True)
    assert apply_binop(ast.Add, dimensionless(100), pct) == 119
    assert apply_binop(ast.Sub, dimensionless(100), pct) == 81


def test_pow_and_mod_require_plain_numbers() -> None:
    assert apply_binop(ast.Pow, dimensionless(2), dimensionless(8)) == 256
    assert apply_binop(ast.Mod, dimensionless(10), dimensionless(3)) == 1
    with pytest.raises(UnsafeExpressionError):
        apply_binop(ast.Pow, unit_quantity(UNITS["km"]), dimensionless(2))


def test_division_by_zero_raises() -> None:
    with pytest.raises(ZeroDivisionError):
        apply_binop(ast.Div, dimensionless(1), dimensionless(0))


def test_division_preserves_pace_unit_and_composite_dimensions() -> None:
    for distance, pace_unit in (("km", "_pace_km"), ("mi", "_pace_mi")):
        pace = apply_binop(ast.Div, Quantity(60, TIME), unit_quantity(UNITS[distance]))
        assert pace.unit is UNITS[pace_unit]

    composite = apply_binop(
        ast.Div,
        unit_quantity(UNITS["km"]),
        unit_quantity(UNITS["kg"]),
    )
    assert composite.unit is None
    assert composite.mag == 1000


def test_unsupported_binary_operator_is_rejected() -> None:
    with pytest.raises(UnsafeExpressionError, match="unsupported operator"):
        apply_binop(ast.BitXor, dimensionless(2), dimensionless(3))


def test_require_number_rejects_units() -> None:
    assert require_number(dimensionless(7)) == 7
    with pytest.raises(UnsafeExpressionError):
        require_number(unit_quantity(UNITS["km"]))


def test_convert_relabels_display_unit() -> None:
    ten_km = apply_binop(ast.Mult, dimensionless(10), unit_quantity(UNITS["km"]))
    as_mi = convert(ten_km, unit_quantity(UNITS["mi"]))
    value, kind, unit = render(as_mi)
    assert kind == "distance" and unit == "mi"
    assert math.isclose(value, 10000 / 1609.344)


def test_convert_rejects_cross_dimension() -> None:
    ten_km = apply_binop(ast.Mult, dimensionless(10), unit_quantity(UNITS["km"]))
    with pytest.raises(IncompatibleUnitsError):
        convert(ten_km, unit_quantity(UNITS["min"]))


def test_mass_conversions_and_incompatible_dimensions() -> None:
    five_lb = apply_binop(ast.Mult, dimensionless(5), unit_quantity(UNITS["lb"]))
    as_kg = convert(five_lb, unit_quantity(UNITS["kg"]))
    assert math.isclose(render(as_kg)[0], 2.26796185)

    mixed = apply_binop(
        ast.Add,
        apply_binop(ast.Mult, dimensionless(500), unit_quantity(UNITS["g"])),
        apply_binop(ast.Mult, dimensionless(1), unit_quantity(UNITS["kg"])),
    )
    assert mixed.dim == MASS and math.isclose(render(mixed)[0], 1.5)

    ounces = apply_binop(ast.Mult, dimensionless(16), unit_quantity(UNITS["oz"]))
    assert math.isclose(render(convert(ounces, unit_quantity(UNITS["lb"])))[0], 1.0)
    divided = apply_binop(ast.Div, ounces, dimensionless(2))
    assert math.isclose(divided.mag, 0.226796185)
    assert render(divided) == (8.0, "mass", "oz")
    with pytest.raises(IncompatibleUnitsError):
        apply_binop(ast.Add, ounces, unit_quantity(UNITS["km"]))
    assert compare(ast.Eq, ounces, unit_quantity(UNITS["lb"])) is True


def test_render_dimensionless_has_no_unit() -> None:
    assert render(dimensionless(42)) == (42.0, None, None)


def test_compare_equality_and_ordering() -> None:
    assert compare(ast.Eq, dimensionless(5), dimensionless(5)) is True
    assert compare(ast.Eq, dimensionless(5), dimensionless(3)) is False
    assert compare(ast.NotEq, dimensionless(5), dimensionless(3)) is True
    assert compare(ast.Lt, dimensionless(3), dimensionless(5)) is True
    assert compare(ast.Gt, dimensionless(3), dimensionless(5)) is False
    assert compare(ast.LtE, dimensionless(5), dimensionless(5)) is True
    assert compare(ast.GtE, dimensionless(4), dimensionless(5)) is False


def test_compare_equality_tolerates_float_noise() -> None:
    assert compare(ast.Eq, dimensionless(0.1 + 0.2), dimensionless(0.3)) is True
    assert compare(ast.NotEq, dimensionless(0.1 + 0.2), dimensionless(0.3)) is False


def test_compare_is_unit_aware() -> None:
    five_km = apply_binop(ast.Mult, dimensionless(5), unit_quantity(UNITS["km"]))
    five_thousand_m = apply_binop(ast.Mult, dimensionless(5000), unit_quantity(UNITS["m"]))
    assert compare(ast.Eq, five_km, five_thousand_m) is True
    assert compare(ast.Lt, five_km, five_thousand_m) is False


def test_compare_incompatible_dimensions_raises() -> None:
    with pytest.raises(IncompatibleUnitsError):
        compare(ast.Eq, unit_quantity(UNITS["km"]), dimensionless(5))


def test_compare_rejects_unsupported_ops() -> None:
    with pytest.raises(UnsafeExpressionError):
        compare(ast.Is, dimensionless(1), dimensionless(1))
