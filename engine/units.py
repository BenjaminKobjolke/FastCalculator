"""Unit/dimension-tracking value type for the calculator engine.

Pure stdlib, no GUI. A `Quantity` carries a magnitude in *canonical base units*
(meter, second, kilogram, euro, calendar day) plus dimensional exponents. Plain numbers are
dimensionless quantities that compare numerically equal to a `float`, so the
engine and its callers keep working as if values were still floats.

Units are the single source of truth in `UNITS`; the evaluator resolves a unit
word (e.g. `km`) to a magnitude-1 `Quantity` of that unit, exactly like a
constant. Nothing here touches the AST — units never become strings, so the
whitelist walker (the security boundary) is unchanged.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import NamedTuple

from .errors import CurrencyUnavailableError, IncompatibleUnitsError, UnsafeExpressionError


class Dim(NamedTuple):
    """Integer exponents over length, time, mass, money and calendar days.

    `currency` is empty for euro-based money (and when no money is involved).
    A currency without a rate sets its code, so it never mixes with another one.
    """

    length: int = 0
    time: int = 0
    mass: int = 0
    money: int = 0
    calendar_day: int = 0
    currency: str = ""


DIMLESS = Dim()
LENGTH = Dim(length=1)
TIME = Dim(time=1)
MASS = Dim(mass=1)
MONEY = Dim(money=1)
CALENDAR_DAY = Dim(calendar_day=1)
SPEED = Dim(length=1, time=-1)
PACE = Dim(length=-1, time=1)


@dataclass(frozen=True)
class Unit:
    """A named display unit. `canonical = display_magnitude * factor`.

    `kind` is the display category the GUI branches on ("distance", "time",
    "speed", "pace", "mass", "money"); `dim` is the physical dimension used
    for the algebra.
    """

    name: str
    factor: float
    dim: Dim
    kind: str


# Input unit words (resolved like CONSTANTS) and conversion targets. Unit names
# are reserved and cannot be shadowed by assignments.
UNITS: dict[str, Unit] = {
    # distance (canonical: meter)
    "m": Unit("m", 1.0, LENGTH, "distance"),
    "cm": Unit("cm", 0.01, LENGTH, "distance"),
    "mm": Unit("mm", 0.001, LENGTH, "distance"),
    "inch": Unit("inch", 0.0254, LENGTH, "distance"),
    "ft": Unit("ft", 0.3048, LENGTH, "distance"),
    "km": Unit("km", 1000.0, LENGTH, "distance"),
    "mi": Unit("mi", 1609.344, LENGTH, "distance"),
    # mass (canonical: kilogram)
    "g": Unit("g", 0.001, MASS, "mass"),
    "kg": Unit("kg", 1.0, MASS, "mass"),
    "lb": Unit("lb", 0.45359237, MASS, "mass"),
    "oz": Unit("oz", 0.028349523125, MASS, "mass"),
    # money (canonical: euro)
    "eur": Unit("€", 1.0, MONEY, "money"),
    # time (canonical: second) — also enterable as mm:ss / h:mm:ss literals
    "s": Unit("s", 1.0, TIME, "time"),
    "min": Unit("min", 60.0, TIME, "time"),  # dual role: also the min() function (Call)
    "h": Unit("h", 3600.0, TIME, "time"),
    # calendar duration (canonical: day); intentionally separate from seconds
    "day": Unit("days", 1.0, CALENDAR_DAY, "calendar-days"),
    "week": Unit("weeks", 7.0, CALENDAR_DAY, "calendar-days"),
    # speed (canonical: m/s) — input words and conversion targets
    "kmh": Unit("km/h", 1000.0 / 3600.0, SPEED, "speed"),
    "mph": Unit("mph", 1609.344 / 3600.0, SPEED, "speed"),
    "_speed_m_s": Unit("m/s", 1.0, SPEED, "speed"),
    "_speed_km_s": Unit("km/s", 1000.0, SPEED, "speed"),
    # pace (canonical: s/m) — conversion targets; input pace comes from time/distance
    "_pace_km": Unit("/km", 1.0 / 1000.0, PACE, "pace"),
    "_pace_mi": Unit("/mi", 1.0 / 1609.344, PACE, "pace"),
}

# Default display unit per dimension when a quantity carries none of its own.
_DEFAULT_UNIT: dict[Dim, Unit] = {
    LENGTH: UNITS["km"],
    SPEED: UNITS["kmh"],
    PACE: UNITS["_pace_km"],
    MASS: UNITS["kg"],
}


@dataclass(frozen=True, eq=False)
class Quantity:
    """A magnitude in canonical base units, tagged with a dimension.

    `unit` is the preferred display unit (mostly for length/speed/pace); `None`
    means "use the dimension's default". `percent` marks a `%` literal (always
    dimensionless) so add/sub can apply the Numi "100 + 19%" rule.
    """

    mag: float
    dim: Dim = DIMLESS
    unit: Unit | None = None
    percent: bool = False

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            return self.mag == other.mag and self.dim == other.dim
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            # Backward compat: a dimensionless quantity IS its number.
            return self.dim == DIMLESS and self.mag == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.mag, self.dim))


def dimensionless(value: float) -> Quantity:
    """Wrap a plain number as a dimensionless quantity."""
    return Quantity(float(value), DIMLESS)


def unit_quantity(unit: Unit) -> Quantity:
    """The value a bare unit word resolves to: 1 unit in canonical terms."""
    return Quantity(unit.factor, unit.dim, unit)


def require_number(q: Quantity) -> float:
    """Magnitude of a dimensionless quantity, or reject (functions take numbers)."""
    if q.dim != DIMLESS:
        raise UnsafeExpressionError("functions require plain numbers")
    return q.mag


def _combine_dims(a: Dim, b: Dim, sign: int) -> Dim:
    """Dimension of a product (`sign` 1) or quotient (`sign` -1)."""
    if a.money and b.money and a.currency != b.currency:
        raise CurrencyUnavailableError
    money = a.money + sign * b.money
    return Dim(
        a.length + sign * b.length,
        a.time + sign * b.time,
        a.mass + sign * b.mass,
        money,
        a.calendar_day + sign * b.calendar_day,
        (a.currency or b.currency) if money else "",
    )


def require_same_dim(a: Dim, b: Dim) -> None:
    """Reject different dimensions; currencies that differ only by rate say so."""
    if a == b:
        return
    if a._replace(currency="") == b._replace(currency=""):
        raise CurrencyUnavailableError
    raise IncompatibleUnitsError("incompatible units")


def _pick_unit(dim: Dim, left: Quantity, right: Quantity) -> Unit | None:
    """Display unit for a product/quotient: whichever operand shares the result
    dimension keeps its unit (so `10 * km` stays km); composites carry none."""
    if left.dim == dim and left.unit is not None:
        return left.unit
    if right.dim == dim and right.unit is not None:
        return right.unit
    return None


def _require_dimless(left: Quantity, right: Quantity) -> None:
    if left.dim != DIMLESS or right.dim != DIMLESS:
        raise UnsafeExpressionError("powers and modulo require plain numbers")


def _add_sub(op: type[ast.operator], left: Quantity, right: Quantity) -> Quantity:
    if right.percent:  # Numi percent: "100 + 19%" == 100 + 19% of 100
        delta = left.mag * right.mag
        mag = left.mag + delta if op is ast.Add else left.mag - delta
        return Quantity(mag, left.dim, left.unit)
    if op is ast.Add and left.dim == TIME and right.dim == PACE:
        left, right = right, left
    if left.dim == PACE and right.dim == TIME:
        # A duration adjusts a pace per the pace's own display distance.
        unit = left.unit or _DEFAULT_UNIT[PACE]
        right = Quantity(right.mag * unit.factor, PACE, unit)
    require_same_dim(left.dim, right.dim)
    mag = left.mag + right.mag if op is ast.Add else left.mag - right.mag
    return Quantity(mag, left.dim, right.unit or left.unit)


def _time_times_distance(a: Quantity, b: Quantity) -> Quantity | None:
    """A duration times a distance = the duration repeated per unit of that
    distance ("3:22 * 42 km" == 3:22 x 42 = 2:21:24). Result is a time; the
    distance's number (in its own unit) is the multiplier count. Order-independent.
    Without this, `time * distance` would be a meaningless (length, time) value."""
    for t, d in ((a, b), (b, a)):
        if t.dim == TIME and d.dim == LENGTH:
            return Quantity(t.mag * render(d)[0], TIME)
    return None


def _division_unit(dim: Dim, left: Quantity, right: Quantity) -> Unit | None:
    unit = _pick_unit(dim, left, right)
    if left.dim != TIME or right.dim != LENGTH:
        return unit
    if right.unit == UNITS["mi"]:
        return UNITS["_pace_mi"]
    if right.unit == UNITS["km"]:
        return UNITS["_pace_km"]
    return unit


def _divide(left: Quantity, right: Quantity) -> Quantity:
    if right.mag == 0:
        raise ZeroDivisionError("division by zero")
    dim = _combine_dims(left.dim, right.dim, -1)
    unit = _division_unit(dim, left, right)
    return Quantity(left.mag / right.mag, dim, unit)


def apply_binop(op: type[ast.operator], left: Quantity, right: Quantity) -> Quantity:
    """Dimensional algebra for one binary operation. Raises on unit mismatch or
    an unsupported operator (the walker relies on that to stay strict)."""
    if op is ast.Add or op is ast.Sub:
        return _add_sub(op, left, right)
    if op is ast.Mult:
        scaled = _time_times_distance(left, right)
        if scaled is not None:
            return scaled
        dim = _combine_dims(left.dim, right.dim, 1)
        return Quantity(left.mag * right.mag, dim, _pick_unit(dim, left, right))
    if op is ast.Div:
        return _divide(left, right)
    if op is ast.Pow:
        _require_dimless(left, right)
        return dimensionless(left.mag**right.mag)
    if op is ast.Mod:
        _require_dimless(left, right)
        return dimensionless(left.mag % right.mag)
    raise UnsafeExpressionError("unsupported operator")


def convert(q: Quantity, target: Quantity) -> Quantity:
    """Re-express a quantity in a target unit, including speed/pace reciprocals."""
    if target.unit is None:
        raise IncompatibleUnitsError("incompatible units")
    try:
        require_same_dim(q.dim, target.dim)
    except IncompatibleUnitsError:
        if (q.dim, target.dim) not in ((SPEED, PACE), (PACE, SPEED)):
            raise
        if q.mag == 0:
            raise ZeroDivisionError("division by zero")
        return Quantity(1.0 / q.mag, target.dim, target.unit)
    return Quantity(q.mag, q.dim, target.unit)


def render(q: Quantity) -> tuple[float, str | None, str | None]:
    """`(display_magnitude, kind, unit_label)` for the GUI.

    Dimensionless and time results carry no unit label (time is formatted from
    seconds); everything else is divided into its display unit. `kind` is None
    for a plain number, so the GUI keeps its existing decimal-style path.
    """
    if q.dim == DIMLESS:
        return (q.mag, None, None)
    if q.dim == TIME:
        return (q.mag, "time", None)
    unit = q.unit or _DEFAULT_UNIT.get(q.dim)
    if unit is None:  # composite dimension with no default (e.g. area) — raw number
        return (q.mag, None, None)
    return (q.mag / unit.factor, unit.kind, unit.name)
