"""Typed result of evaluating a single calculator line.

Crossing the engine->GUI boundary as a typed object, never a bag-of-keys dict.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .units import Quantity, render
from .dates import CalendarOffset


@dataclass(frozen=True)
class EvalResult:
    """Outcome of evaluating one line.

    `assigned_name` is set only when the line was an assignment ("x = ...");
    it lets the GUI know a variable was defined. `kind`/`unit` describe a
    unit-bearing result ("distance"/"km", "pace"/"/km", "time"/None, ...) so the
    GUI can render it; both are None for a plain number, whose `value` is the
    number itself exactly as before. A plain number may still carry a `unit`
    with `kind` None: that is a display-only label recovered from an unknown
    unit word ("60 Watt"), carrying no dimension and no conversion.
    `quantity` is the raw computed value, kept so the document layer can carry
    units through the `$sum` running total.
    A `percent` kind displays a dimensionless quantity multiplied by 100 while
    `quantity` retains its raw magnitude.
    A comparison result has `kind` "bool" and its localized word in `text`;
    `quantity` stays None so it never feeds the `$sum` total. `continued` is
    True when the line was a leading-operator continuation ("$sum OP x") —
    the document layer uses it to replace the running total with this
    result instead of adding to it (adding would double-count the sum
    already folded into `quantity`).
    `contributes_to_total` keeps display-only quantities out of group totals,
    labels and statistics while they remain available to assignments and `$prev`.
    """

    success: bool
    value: float | None = None
    error: str | None = None
    assigned_name: str | None = None
    kind: str | None = None
    unit: str | None = None
    quantity: Quantity | None = None
    text: str | None = None
    continued: bool = False
    summary: bool = False
    statistic: str | None = None
    contributes_to_total: bool = True
    referenced_names: tuple[str, ...] = ()
    category_references: tuple[str, ...] = ()
    calendar_date: date | None = None
    calendar_offset: CalendarOffset | None = None

    @property
    def displayable(self) -> bool:
        """Whether a successful result has content the UI can present."""
        return self.success and (
            self.value is not None
            or self.text is not None
            or self.calendar_date is not None
            or self.calendar_offset is not None
        )

    @classmethod
    def ok(cls, value: float, assigned_name: str | None = None) -> EvalResult:
        return cls(success=True, value=value, assigned_name=assigned_name)

    @classmethod
    def fail(cls, message: str) -> EvalResult:
        return cls(success=False, error=message)

    @classmethod
    def from_bool(cls, truth: bool, text: str) -> EvalResult:
        """A comparison outcome: numeric 1/0 plus the localized display word
        (`value` stays a float so every existing None-guard keeps working)."""
        return cls(success=True, value=1.0 if truth else 0.0, kind="bool", text=text)

    @classmethod
    def from_radix(
        cls,
        q: Quantity,
        text: str,
        assigned_name: str | None = None,
        continued: bool = False,
        summary: bool = False,
        statistic: str | None = None,
        contributes_to_total: bool = True,
    ) -> EvalResult:
        """Build a radix display result while retaining its computed quantity."""

        return cls(
            success=True,
            value=q.mag,
            assigned_name=assigned_name,
            kind="radix",
            quantity=q,
            text=text,
            continued=continued,
            summary=summary,
            statistic=statistic,
            contributes_to_total=contributes_to_total,
        )

    @classmethod
    def from_percent(
        cls,
        q: Quantity,
        assigned_name: str | None = None,
        continued: bool = False,
        summary: bool = False,
        statistic: str | None = None,
        contributes_to_total: bool = True,
    ) -> EvalResult:
        """Build a percent display result while retaining its computed quantity."""
        return cls(
            success=True,
            value=q.mag * 100,
            assigned_name=assigned_name,
            kind="percent",
            quantity=q,
            continued=continued,
            summary=summary,
            statistic=statistic,
            contributes_to_total=contributes_to_total,
        )

    @classmethod
    def from_percent_ratio(
        cls,
        q: Quantity,
        assigned_name: str | None = None,
        continued: bool = False,
        summary: bool = False,
        statistic: str | None = None,
    ) -> EvalResult:
        """Keep the numeric ratio unchanged while marking its display and aggregation."""
        return cls(
            success=True,
            value=q.mag,
            assigned_name=assigned_name,
            kind="percent_ratio",
            quantity=q,
            continued=continued,
            summary=summary,
            statistic=statistic,
            contributes_to_total=False,
        )

    @classmethod
    def from_quantity(
        cls,
        q: Quantity,
        assigned_name: str | None = None,
        continued: bool = False,
        unit_label: str | None = None,
        summary: bool = False,
        statistic: str | None = None,
    ) -> EvalResult:
        """Build a result from a computed quantity, splitting it into the display
        magnitude plus its `kind`/`unit` labels (and keeping the quantity itself).

        `unit_label` is the display-only word recovered from an unknown unit
        ("Watt"). A real unit always wins, so it applies only when the quantity
        rendered none of its own.
        """
        value, kind, unit = render(q)
        return cls(
            success=True,
            value=value,
            assigned_name=assigned_name,
            kind=kind,
            unit=unit if unit is not None else unit_label,
            quantity=q,
            continued=continued,
            summary=summary,
            statistic=statistic,
        )
