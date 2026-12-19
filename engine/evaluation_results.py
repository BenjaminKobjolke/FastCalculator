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
    name = prepared.assigned_name
    if isinstance(value, date):
        if name is not None:
            scope[name] = value
        return EvalResult(success=True, assigned_name=name, calendar_date=value,
                          contributes_to_total=False, referenced_names=prepared.referenced_names)
    if isinstance(value, CalendarOffset):
        if name is not None:
            scope[name] = value
        return EvalResult(success=True, assigned_name=name, calendar_offset=value,
                          contributes_to_total=False, referenced_names=prepared.referenced_names)
    if prepared.percent_ratio and value.dim != DIMLESS:
        raise ValueError("percent ratio requires a dimensionless result")
    if prepared.radix is not None:
        if value.dim != DIMLESS or value.mag != int(value.mag):
            raise ValueError("radix output requires a whole, dimensionless number")
        if name is not None:
            scope[name] = value
        result = EvalResult.from_radix(
            value, format_radix(int(value.mag), prepared.radix), name,
            continued=prepared.continued, summary=prepared.summary,
            statistic=prepared.statistic_names.get(prepared.direct_statistic)
            if prepared.direct_statistic else None,
            contributes_to_total=not prepared.percent_ratio,
        )
    elif prepared.as_percent:
        if value.dim != DIMLESS:
            raise ValueError("percent output requires a dimensionless number")
        if name is not None:
            scope[name] = value
        result = EvalResult.from_percent(
            value, assigned_name=name, continued=prepared.continued,
            summary=prepared.summary,
            statistic=prepared.statistic_names.get(prepared.direct_statistic)
            if prepared.direct_statistic else None,
            contributes_to_total=not prepared.percent_ratio,
        )
    else:
        if name is not None:
            scope[name] = value
        if prepared.percent_ratio:
            result = EvalResult.from_percent_ratio(
                value, assigned_name=name, continued=prepared.continued,
                summary=prepared.summary,
                statistic=prepared.statistic_names.get(prepared.direct_statistic)
                if prepared.direct_statistic else None,
            )
        else:
            result = EvalResult.from_quantity(
                value, assigned_name=name, continued=prepared.continued,
                unit_label=_unit_label(prepared.dropped_words), summary=prepared.summary,
                statistic=prepared.statistic_names.get(prepared.direct_statistic)
                if prepared.direct_statistic else None,
            )
    return replace(result, referenced_names=prepared.referenced_names,
                   category_references=prepared.category_labels)


def _unit_label(dropped: tuple[str, ...]) -> str | None:
    distinct = set(dropped)
    return dropped[0] if len(distinct) == 1 else None
