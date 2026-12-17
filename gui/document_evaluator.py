"""Evaluate a whole multi-line document into per-line results.

Deliberately Qt-free so the notepad logic is unit-testable without a display.
A fresh scope is built on every call and lines run top-to-bottom, so deleting or
editing an earlier line correctly updates every line that depends on it.
"""

from __future__ import annotations

import ast
import re
from dataclasses import replace
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from engine import EvalResult, evaluate
from engine.currency import CURRENCY_UNAVAILABLE, currency_scope
from engine.errors import IncompatibleUnitsError
from engine.inline import STATISTIC_VARS, scope_key
from engine.numbers import grouping_separator, strip_grouping
from engine.preprocess import has_inline_var, starts_with_binary_op
from engine.units import Quantity, apply_binop, dimensionless
from gui.group_statistics import GroupStatistics


class Style(NamedTuple):
    """How a line writes numbers, so its result can be written the same way."""

    sep: str
    places: int | None
    grouped: bool


# What a line with no numbers of its own implies: plain, ungrouped, "." decimals.
_PLAIN_STYLE = Style(".", None, False)

# A decimal number in the raw input: capture the separator and the fraction.
_INPUT_DECIMAL_RE = re.compile(r"\d+([.,])(\d+)")
# Every position in an integer part that a thousands separator goes in front of.
_THOUSANDS_RE = re.compile(r"(?<=\d)(?=(?:\d{3})+$)")

_SUM_KEY = scope_key("sum")
_PREV_KEY = scope_key("prev")

# A group needs at least this many contributing lines before its total is worth
# showing — otherwise a lone line would just echo itself one row down.
_MIN_TOTAL_LINES = 2


def evaluate_document(text: str, rates: Mapping[str, float] | None = None) -> list[EvalResult]:
    """Return one EvalResult per line of `text`, sharing a fresh variable scope.

    Also feeds the `$sum` inline variable: `_SUM_KEY` is injected before each
    line as the running total of the successful results *above* it in the current
    group (a contiguous block of lines; a blank line starts a new group). The
    total is a `Quantity`, so units flow through `$sum` and leading-operator
    continuations ("5 km" + "3 km" -> "8 km"; a pace line then "* 42 km" -> a
    finish time). A dimension-incompatible result restarts the total from itself,
    so mixing units never errors and plain-number groups behave exactly as before.

    A leading-operator line ("- 100", "* 3") already folds the running total
    into its own result (the engine rewrote it to "$sum - 100"), so its result
    *replaces* the total rather than adding to it — adding would double-count
    the sum already inside `result.quantity`. `result.continued` (set by the
    engine) is what tells the two cases apart.

    The blank line that closes a group carries that group's total as its own
    result, so a block of numbers totals itself without anyone typing `$sum`.
    Assignments suppress the automatic group total.
    """
    scope: dict[str, Quantity] = currency_scope(rates or {})
    results: list[EvalResult] = []
    group_total: Quantity = dimensionless(0.0)
    contributing = 0
    labels: set[str] = set()
    assigns = False
    previous: Quantity | None = None
    stats = GroupStatistics()
    for line in text.split("\n"):
        if not line.strip():
            result = _group_total_result(group_total, contributing, labels, assigns)
            results.append(result)
            if result.success and result.quantity is not None:
                previous = result.quantity
            group_total, contributing, labels, assigns = dimensionless(0.0), 0, set(), False
            stats = GroupStatistics()
            continue
        scope[_SUM_KEY] = group_total
        if previous is None:
            scope.pop(_PREV_KEY, None)
        else:
            scope[_PREV_KEY] = previous
        for name in STATISTIC_VARS:
            scope.pop(scope_key(name), None)
            value = stats.get(name)
            if value is not None:
                scope[scope_key(name)] = value
        result = evaluate(line, scope)
        # `$count` is a plain number: it counts lines, not the labelled unit.
        labelled = result.statistic not in (None, "count")
        if result.success and labelled and result.kind is None and stats.common_label:
            result = replace(result, unit=stats.common_label)
        results.append(result)
        if result.success and result.assigned_name:
            assigns = True
        if result.success and result.quantity is not None:
            previous = result.quantity
            if result.summary:
                continue
            contributing += 1
            if result.kind is None and result.unit is not None:
                labels.add(result.unit)
            stats.add(result.quantity, result.unit if result.kind is None else None)
            if result.continued:
                group_total = result.quantity
            else:
                try:
                    group_total = apply_binop(ast.Add, group_total, result.quantity)
                except IncompatibleUnitsError:
                    group_total = result.quantity
    return results


def _group_total_result(
    total: Quantity, contributing: int, labels: set[str], assigns: bool
) -> EvalResult:
    """Return the total for a group's closing blank line.

    Assignment groups are scratch calculations and show no total. Groups with
    fewer than two contributors stay empty; unit labels carry through only when
    every contributing line agrees.
    """
    if assigns or contributing < _MIN_TOTAL_LINES:
        return EvalResult.fail("empty")
    label = next(iter(labels)) if len(labels) == 1 else None
    return EvalResult.from_quantity(total, unit_label=label)


def inherited_styles(lines: list[str]) -> list[Style | None]:
    """Per-line group decimal style to inherit, or None.

    A line inherits its group's `(separator, place count)` only when it carries
    no decimals of its own and either references an inline `$`-variable or starts
    with a binary operator (an implicit `$sum` continuation) — so `$sum - 35%`
    and `- 500` under a `,00` group render `,00` too. Mirrors the grouping in
    `evaluate_document`: a blank line starts a new group, and only lines *above*
    the current one contribute the style.
    """
    styles: list[Style | None] = []
    group = _PLAIN_STYLE
    for line in lines:
        style = _input_decimal_style(line)
        # The blank line closing a group shows that group's total, so it
        # inherits the style — checked before the reset, or the style is gone.
        blank = not line.strip()
        inherits = blank or has_inline_var(line) or starts_with_binary_op(line)
        if style.places is None and group.places is not None and inherits:
            styles.append(group)
        else:
            styles.append(None)
        if blank:
            group = _PLAIN_STYLE
        if style.places is not None:
            group = Style(style.sep, max(group.places or 0, style.places), style.grouped)
    return styles


def format_result(
    result: EvalResult,
    line: str | None = None,
    inherited: Style | None = None,
    max_decimals: int | None = None,
) -> str:
    """Render a result as the short text shown in the results pane.

    Empty lines and errors render as blank so the pane stays quiet while typing.
    When `line` has explicit decimals ("100,00"), the output mirrors its decimal
    separator and place count so "100,00 + 19%" reads back as "119,00". When the
    line has none of its own, `inherited` (the group's style, for `$sum` lines)
    is used instead. `max_decimals` (the persisted `/round` setting) caps the
    fraction digits of plain numbers — it rounds, never pads.
    """
    if not result.success or result.value is None:
        return ""
    # Comparison results carry their localized word; never decimal-styled.
    if result.kind == "bool":
        return result.text or ""
    if result.kind == "radix":
        return result.text or ""
    # Unit-bearing results render from their kind; time/pace as clock text, the
    # rest as a number with a unit suffix (keeping the input's decimal separator).
    if result.kind == "time":
        return _format_hms(result.value)
    if result.kind == "pace":
        return f"{_format_mmss(result.value)} {result.unit}"
    if result.kind in ("distance", "speed", "mass"):
        return f"{_format_quantity(result.value, line, inherited)} {result.unit}"
    style = _input_decimal_style(line) if line else _PLAIN_STYLE
    if style.places is None and inherited is not None:
        style = inherited
    places = style.places
    if places is not None and max_decimals is not None:
        places = min(places, max_decimals)
    if places is None:
        if max_decimals is None:
            number = _format_number(result.value)
        else:
            number = _format_capped(result.value, max_decimals)
    else:
        number = f"{result.value:.{places}f}".replace(".", style.sep)
    number = _grouped(number, style)
    # A plain number with a unit carries a display-only label ("60 Watt").
    return f"{number} {result.unit}" if result.unit is not None else number


def pane_texts(
    lines: Sequence[str],
    results: Sequence[EvalResult],
    *,
    currency_hint: str,
    max_decimals: int | None = None,
) -> list[str]:
    """Render result rows and show a caller-localized hint for missing rates."""
    styles = inherited_styles(list(lines))
    return [
        currency_hint
        if result.error == CURRENCY_UNAVAILABLE
        else format_result(result, line, style, max_decimals)
        for line, result, style in zip(lines, results, styles, strict=True)
    ]


def _format_hms(seconds: float) -> str:
    """Whole seconds as `h:mm:ss` (or `m:ss` when under an hour)."""
    total = round(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _format_mmss(seconds: float) -> str:
    """Pace as `m:ss` (seconds per km/mi)."""
    total = round(seconds)
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def _format_quantity(value: float, line: str | None, inherited: Style | None) -> str:
    """Numeric part of a distance/speed result: 4 significant figures, with the
    input line's decimal separator (or the inherited group style)."""
    style = _input_decimal_style(line) if line else _PLAIN_STYLE
    if style.sep == "." and inherited is not None:
        style = inherited
    return _grouped(f"{value:.4g}".replace(".", style.sep), style)


def _input_decimal_style(line: str) -> Style:
    """The decimal separator, fraction length and grouping the input line used.

    A grouped number is read through `strip_grouping` first, so its group digits
    ("34.234,89" -> "234") are not mistaken for a three-place fraction. Its
    decimal separator is the one grouping did *not* use.
    """
    group_sep = grouping_separator(line)
    if group_sep is None:
        matches = _INPUT_DECIMAL_RE.findall(line)
        if not matches:
            return _PLAIN_STYLE
        return Style(matches[0][0], max(len(frac) for _, frac in matches), False)
    matches = _INPUT_DECIMAL_RE.findall(strip_grouping(line))
    places = max((len(frac) for _, frac in matches), default=None)
    return Style("," if group_sep == "." else ".", places, True)


def _grouped(number: str, style: Style) -> str:
    """Add thousands separators to an already-formatted number, if the style asks.

    The group separator is whichever of `.`/`,` the decimal point is not.
    """
    if not style.grouped or "e" in number:
        return number
    head, _, fraction = number.partition(style.sep)
    head = _THOUSANDS_RE.sub("." if style.sep == "," else ",", head)
    return f"{head}{style.sep}{fraction}" if fraction else head


def _format_capped(value: float, max_decimals: int) -> str:
    """Round to at most `max_decimals` fraction digits, trimming trailing zeros
    (cap, don't pad: 3.14159 -> "3.14", 5.0 -> "5", 2.5 -> "2.5")."""
    text = f"{value:.{max_decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _format_number(value: float) -> str:
    # Show integers without a trailing ".0"; trim float noise to 10 sig digits.
    if value == int(value) and abs(value) < 1e16:
        return str(int(value))
    return f"{value:.10g}"
