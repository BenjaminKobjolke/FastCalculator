"""Construct the result family for a successfully evaluated expression."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from .dates import CalendarOffset
from .expression_preparation import PreparedExpression
from .radix import format_radix
from .result import EvalResult
from .units import DIMLESS
from .walker import Scope, Value


def build_result(prepared: PreparedExpression, value: Value, scope: Scope) -> EvalResult:
    if isinstance(value, date):
        return _build_date_result(prepared, value, scope)
    if isinstance(value, CalendarOffset):
        return _build_offset_result(prepared, value, scope)
    if prepared.percent_ratio and value.dim != DIMLESS:
        raise ValueError("percent ratio requires a dimensionless result")
    if prepared.radix is not None:
        result = _build_radix_result(prepared, value, scope)
    elif prepared.as_percent:
        result = _build_percent_result(prepared, value, scope)
    else:
        result = _build_quantity_result(prepared, value, scope)
    return replace(result, referenced_names=prepared.referenced_names,
                   category_references=prepared.category_labels)


def _assign(prepared: PreparedExpression, value: Value, scope: Scope) -> None:
    if prepared.assigned_name is not None:
        scope[prepared.assigned_name] = value


def _build_date_result(prepared: PreparedExpression, value: date, scope: Scope) -> EvalResult:
    _assign(prepared, value, scope)
    return EvalResult(success=True, assigned_name=prepared.assigned_name, calendar_date=value,
                      contributes_to_total=False, referenced_names=prepared.referenced_names)


def _build_offset_result(
    prepared: PreparedExpression, value: CalendarOffset, scope: Scope
) -> EvalResult:
    _assign(prepared, value, scope)
    return EvalResult(success=True, assigned_name=prepared.assigned_name, calendar_offset=value,
                      contributes_to_total=False, referenced_names=prepared.referenced_names)


def _build_radix_result(prepared: PreparedExpression, value: Value, scope: Scope) -> EvalResult:
    if value.dim != DIMLESS or value.mag != int(value.mag):
        raise ValueError("radix output requires a whole, dimensionless number")
    _assign(prepared, value, scope)
    return EvalResult.from_radix(
        value, format_radix(int(value.mag), prepared.radix), prepared.assigned_name,
        continued=prepared.continued, summary=prepared.summary,
        statistic=_statistic(prepared), contributes_to_total=not prepared.percent_ratio,
    )


def _build_percent_result(
    prepared: PreparedExpression, value: Value, scope: Scope
) -> EvalResult:
    if value.dim != DIMLESS:
        raise ValueError("percent output requires a dimensionless number")
    _assign(prepared, value, scope)
    return EvalResult.from_percent(
        value, assigned_name=prepared.assigned_name, continued=prepared.continued,
        summary=prepared.summary, statistic=_statistic(prepared),
        contributes_to_total=not prepared.percent_ratio,
    )


def _build_quantity_result(
    prepared: PreparedExpression, value: Value, scope: Scope
) -> EvalResult:
    _assign(prepared, value, scope)
    if prepared.percent_ratio:
        return EvalResult.from_percent_ratio(
            value, assigned_name=prepared.assigned_name, continued=prepared.continued,
            summary=prepared.summary, statistic=_statistic(prepared),
        )
    return EvalResult.from_quantity(
        value, assigned_name=prepared.assigned_name, continued=prepared.continued,
        unit_label=_unit_label(prepared.dropped_words), summary=prepared.summary,
        statistic=_statistic(prepared),
    )


def _statistic(prepared: PreparedExpression) -> str | None:
    if prepared.direct_statistic is None:
        return None
    return prepared.statistic_names.get(prepared.direct_statistic)


def _unit_label(dropped: tuple[str, ...]) -> str | None:
    distinct = set(dropped)
    return dropped[0] if len(distinct) == 1 else None
