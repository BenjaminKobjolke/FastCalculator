"""Unit tests for converting between speed and pace, which are reciprocals."""

from __future__ import annotations

import ast

import pytest

from engine.comparison import compare
from engine.errors import IncompatibleUnitsError
from engine.units import (
    LENGTH,
    PACE,
    SPEED,
    UNITS,
    Quantity,
    Unit,
    apply_binop,
    convert,
    unit_quantity,
)


@pytest.mark.parametrize(
    ("source", "target", "magnitude"),
    [
        (Quantity(12 / 3.6, SPEED, UNITS["kmh"]), UNITS["_pace_km"], 300 / 1000),
        (Quantity(12 / 3.6, SPEED, UNITS["kmh"]), UNITS["_pace_mi"], 0.3),
        (Quantity(300 / 1000, PACE, UNITS["_pace_km"]), UNITS["kmh"], 12 / 3.6),
        (Quantity(300 / 1609.344, PACE, UNITS["_pace_mi"]), UNITS["mph"], 1609.344 / 300),
        (Quantity(-12 / 3.6, SPEED, UNITS["kmh"]), UNITS["_pace_km"], -300 / 1000),
        (Quantity(0.0, SPEED, UNITS["kmh"]), UNITS["mph"], 0.0),
        (Quantity(0.0, PACE, UNITS["_pace_km"]), UNITS["_pace_mi"], 0.0),
    ],
)
def test_convert_speed_and_pace_to_target_unit(
    source: Quantity, target: Unit, magnitude: float
) -> None:
    converted = convert(source, unit_quantity(target))
    assert converted.mag == pytest.approx(magnitude)
    assert converted.dim == target.dim
    assert converted.unit is target


@pytest.mark.parametrize("dimension", [SPEED, PACE])
@pytest.mark.parametrize("zero", [0.0, -0.0])
def test_convert_zero_speed_or_pace_to_inverse_raises(
    dimension: tuple[int, ...], zero: float
) -> None:
    source_unit = UNITS["kmh"] if dimension == SPEED else UNITS["_pace_km"]
    target_unit = UNITS["_pace_km"] if dimension == SPEED else UNITS["kmh"]
    with pytest.raises(ZeroDivisionError):
        convert(Quantity(zero, dimension, source_unit), unit_quantity(target_unit))


def test_convert_rejects_inverse_without_target_unit_and_unrelated_inverse() -> None:
    with pytest.raises(IncompatibleUnitsError):
        convert(Quantity(1, SPEED), Quantity(1, PACE))
    with pytest.raises(IncompatibleUnitsError):
        convert(Quantity(1, LENGTH), unit_quantity(UNITS["min"]))


@pytest.mark.parametrize("op", [ast.Add, ast.Sub])
@pytest.mark.parametrize("reverse", [False, True])
def test_speed_and_pace_arithmetic_remains_incompatible(
    op: type[ast.operator], reverse: bool
) -> None:
    speed, pace = Quantity(1, SPEED), Quantity(1, PACE)
    with pytest.raises(IncompatibleUnitsError):
        apply_binop(op, pace, speed) if reverse else apply_binop(op, speed, pace)


@pytest.mark.parametrize("op", [ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE])
@pytest.mark.parametrize("reverse", [False, True])
def test_speed_and_pace_comparison_remains_incompatible(
    op: type[ast.cmpop], reverse: bool
) -> None:
    speed, pace = Quantity(1, SPEED), Quantity(1, PACE)
    with pytest.raises(IncompatibleUnitsError):
        compare(op, pace, speed) if reverse else compare(op, speed, pace)
