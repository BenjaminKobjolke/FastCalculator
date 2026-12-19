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
from gui.grand_total import TOTAL_UNIT_CONFLICT
from gui.category_sums import CATEGORY_UNIT_CONFLICT
from gui.group_statistics import add_to_total, group_total_result
from gui.document_state import DocumentState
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
    state = DocumentState(scope=currency_scope(rates or {}))
    for line in text.split("\n"):
        if not line.strip():
            _close_group(state)
            continue
        _prepare_scope(state)
        total_readout = uses_inline_var(line, "total")
        result = _evaluate_line(state, line, total_readout, today)
        result = _decorate_result(state, result, total_readout)
        state.results.append(result)
        _advance_document(state, line, result, total_readout)
    return state.results


def _close_group(state: DocumentState) -> None:
    group = state.group
    if group.contributing:
        label = next(iter(group.labels)) if len(group.labels) == 1 else None
        state.completed_total.add_group(group.total, label)
    result = group_total_result(group.total, group.contributing, group.labels, group.assigns)
    state.results.append(result)
    if result.success and result.quantity is not None:
        state.previous = result.quantity
    group.reset()


def _prepare_scope(state: DocumentState) -> None:
    scope = state.scope
    scope[_SUM_KEY] = state.group.total
    if state.completed_total.conflicted:
        scope.pop(_TOTAL_KEY, None)
    else:
        scope[_TOTAL_KEY] = state.completed_total.quantity or dimensionless(0.0)
    if state.previous is None:
        scope.pop(_PREV_KEY, None)
    else:
        scope[_PREV_KEY] = state.previous
    for name in STATISTIC_VARS:
        scope.pop(scope_key(name), None)
        value = state.group.statistics.get(name)
        if value is not None:
            scope[scope_key(name)] = value


def _evaluate_line(state: DocumentState, line: str, total_readout: bool, today: date | None) -> EvalResult:
    if total_readout and state.completed_total.conflicted:
        return EvalResult.fail(TOTAL_UNIT_CONFLICT)
    stripped = line.lstrip()
    rhs = stripped.partition("=")[2].lstrip() if "=" in stripped else stripped
    if state.group.contributing == 0 and rhs.startswith("-"):
        sum_value = state.scope.pop(_SUM_KEY, None)
        try:
            return evaluate(line, state.scope, category_lookup=state.categories.lookup, today=today)
        finally:
            if sum_value is not None:
                state.scope[_SUM_KEY] = sum_value
    return evaluate(line, state.scope, category_lookup=state.categories.lookup, today=today)


def _decorate_result(state: DocumentState, result: EvalResult, total_readout: bool) -> EvalResult:
    stats = state.group.statistics
    if result.success and result.statistic not in (None, "count") and result.kind is None and stats.common_label:
        result = replace(result, unit=stats.common_label)
    if result.success and result.quantity is not None and total_readout and result.kind is None and result.unit is None:
        result = replace(result, unit=state.completed_total.display_label)
    if result.success and result.category_references and result.kind is None and result.unit is None:
        labels = {state.categories.display_label(name) for name in result.category_references}
        if len(labels) == 1:
            result = replace(result, unit=next(iter(labels)))
    return result


def _advance_document(state: DocumentState, line: str, result: EvalResult, total_readout: bool) -> None:
    group = state.group
    if result.success and result.assigned_name and not total_readout:
        group.assigns = True
    if result.success and result.quantity is not None:
        state.previous = result.quantity
        label, _ = split_label_and_expression(line)
        if label and not result.summary and result.contributes_to_total:
            state.categories.add(label, result.quantity, result.unit if result.kind is None else None)
        state.results[-1] = result
        if _is_derived(result, line, total_readout):
            return
        group.contributing += 1
        if result.kind is None and result.unit is not None:
            group.labels.add(result.unit)
        group.statistics.add(result.quantity, result.unit if result.kind is None else None)
        if result.continued or {group.total.dim, result.quantity.dim} == {TIME, PACE}:
            group.total = result.quantity
        else:
            group.total = add_to_total(group.total, result.quantity)
    elif result.success and (result.calendar_date is not None or result.calendar_offset is not None):
        state.previous = result.calendar_date if result.calendar_date is not None else result.calendar_offset
        if result.assigned_name:
            group.assigns = True


def _is_derived(result: EvalResult, line: str, total_readout: bool) -> bool:
    return total_readout or bool(result.category_references) or not result.contributes_to_total or (
        (result.summary or uses_inline_var(line, "prev")) and not result.continued
    )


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
