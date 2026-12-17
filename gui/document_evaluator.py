"""Evaluate a whole multi-line document into per-line results.

Deliberately Qt-free so the notepad logic is unit-testable without a display.
A fresh scope is built on every call and lines run top-to-bottom, so deleting or
editing an earlier line correctly updates every line that depends on it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date

from engine import EvalResult, Scope, evaluate
from engine.currency import currency_scope
from engine.errors import CURRENCY_UNAVAILABLE
from engine.inline import STATISTIC_VARS, scope_key
from engine.inline_usage import uses_inline_var
from engine.line_syntax import split_label_and_expression
from engine.units import PACE, TIME, dimensionless
from gui.grand_total import TOTAL_UNIT_CONFLICT, CompletedGroupTotal
from gui.category_sums import CATEGORY_UNIT_CONFLICT, CategorySums
from gui.group_statistics import GroupStatistics, add_to_total, group_total_result
from gui.result_formatting import format_result, inherited_styles

_SUM_KEY = scope_key("sum")
_PREV_KEY = scope_key("prev")
_TOTAL_KEY = scope_key("total")
def evaluate_document(
    text: str, rates: Mapping[str, float] | None = None, *, today: date | None = None
) -> list[EvalResult]:
    """Evaluate lines, excluding derived readouts from group contributions.

    Ordinary quantities add to the group total, continuations replace it, and
    statistic or `$prev` expressions only update the previous result unless they
    are also a running-total continuation. Category readouts never contribute,
    not even as a continuation.
    """
    scope: Scope = {}
    scope.update(currency_scope(rates or {}))
    results: list[EvalResult] = []
    group_total = dimensionless(0.0)
    contributing = 0
    labels: set[str] = set()
    assigns = False
    previous: object | None = None
    completed_total = CompletedGroupTotal()
    stats = GroupStatistics()
    categories = CategorySums()
    for line in text.split("\n"):
        if not line.strip():
            if contributing:
                label = next(iter(labels)) if len(labels) == 1 else None
                completed_total.add_group(group_total, label)
            result = group_total_result(group_total, contributing, labels, assigns)
            results.append(result)
            if result.success and result.quantity is not None:
                previous = result.quantity
            group_total, contributing, labels, assigns = dimensionless(0.0), 0, set(), False
            stats = GroupStatistics()
            continue
        scope[_SUM_KEY] = group_total
        if completed_total.conflicted:
            scope.pop(_TOTAL_KEY, None)
        else:
            total_quantity = completed_total.quantity
            scope[_TOTAL_KEY] = total_quantity or dimensionless(0.0)
        if previous is None:
            scope.pop(_PREV_KEY, None)
        else:
            scope[_PREV_KEY] = previous
        for name in STATISTIC_VARS:
            scope.pop(scope_key(name), None)
            value = stats.get(name)
            if value is not None:
                scope[scope_key(name)] = value
        total_readout = uses_inline_var(line, "total")
        if total_readout and completed_total.conflicted:
            result = EvalResult.fail(TOTAL_UNIT_CONFLICT)
        else:
            # The synthetic zero is only a continuation base; don't let it
            # reinterpret a leading signed time or pace as binary addition.
            stripped = line.lstrip()
            rhs = stripped.partition("=")[2].lstrip() if "=" in stripped else stripped
            if contributing == 0 and rhs.startswith("-"):
                sum_value = scope.pop(_SUM_KEY, None)
                try:
                    result = evaluate(line, scope, category_lookup=categories.lookup, today=today)
                finally:
                    if sum_value is not None:
                        scope[_SUM_KEY] = sum_value
            else:
                result = evaluate(line, scope, category_lookup=categories.lookup, today=today)
        labelled = result.statistic not in (None, "count")
        if result.success and labelled and result.kind is None and stats.common_label:
            result = replace(result, unit=stats.common_label)
        if (
            result.success
            and result.quantity is not None
            and total_readout
            and result.kind is None
            and result.unit is None
        ):
            result = replace(result, unit=completed_total.display_label)
        results.append(result)
        if result.success and result.assigned_name and not total_readout:
            assigns = True
        if result.success and result.quantity is not None:
            previous = result.quantity
            label, _ = split_label_and_expression(line)
            if label and not result.summary and result.contributes_to_total:
                categories.add(
                    label,
                    result.quantity,
                    result.unit if result.kind is None else None,
                )
            if (
                result.category_references
                and result.kind is None
                and result.unit is None
            ):
                display_labels = {
                    categories.display_label(category)
                    for category in result.category_references
                }
                if len(display_labels) == 1:
                    result = replace(result, unit=next(iter(display_labels)))
                results[-1] = result
            derived_readout = result.summary or uses_inline_var(line, "prev")
            if (
                total_readout
                or result.category_references
                or not result.contributes_to_total
                or (derived_readout and not result.continued)
            ):
                continue
            contributing += 1
            if result.kind is None and result.unit is not None:
                labels.add(result.unit)
            stats.add(result.quantity, result.unit if result.kind is None else None)
            if result.continued:
                group_total = result.quantity
            else:
                if {group_total.dim, result.quantity.dim} == {TIME, PACE}:
                    group_total = result.quantity
                    continue
                group_total = add_to_total(group_total, result.quantity)
        elif result.success and (
            result.calendar_date is not None or result.calendar_offset is not None
        ):
            previous = (
                result.calendar_date
                if result.calendar_date is not None
                else result.calendar_offset
            )
            if result.assigned_name:
                assigns = True
    return results


def pane_texts(
    lines: Sequence[str],
    results: Sequence[EvalResult],
    *,
    currency_hint: str,
    total_hint: str = "",
    category_hint: str = "",
    max_decimals: int | None = None,
) -> list[str]:
    """Render result rows with caller-localized currency and total hints."""
    styles = inherited_styles(list(lines), results)
    return [
        currency_hint
        if result.error == CURRENCY_UNAVAILABLE
        else total_hint
        if result.error == TOTAL_UNIT_CONFLICT
        else category_hint
        if result.error == CATEGORY_UNIT_CONFLICT
        else format_result(result, line, style, max_decimals)
        for line, result, style in zip(lines, results, styles, strict=True)
    ]
