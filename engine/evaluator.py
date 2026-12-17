"""Safe evaluation of a single calculator line.

Security model: we parse with the stdlib `ast` (never eval/exec) and hand the
tree to the whitelist walker in `walker.py`, which is the security boundary.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import replace
from datetime import date

from .comparison import compare
from .category_references import parse_category_references
from .dates import CALENDAR_UNIT_ALIASES, CalendarOffset, RELATIVE_DATE_NAMES
from .date_preprocess import restore_date_tokens
from .errors import EmptyLineError, EngineError, UnsafeExpressionError
from .functions import CONSTANTS, FUNCTIONS
from .inline import STATISTIC_VARS, scope_key
from .phrases import is_percent_ratio, split_percent_output
from .preprocess import (
    _LEADING_OP_RE,
    normalize,
    split_assignment,
    strip_label,
    strip_unknown_words,
    uses_german_comparison,
)
from .radix import format_radix, split_radix_output
from .result import EvalResult
from .units import DIMLESS, UNITS, Quantity, dimensionless
from .walker import Scope, eval_node
from .words import BOOL_TEXT


def evaluate(
    line: str,
    scope: Scope,
    *,
    today: date | None = None,
    category_lookup: Callable[[str], Quantity] | None = None,
) -> EvalResult:
    """Evaluate one line against `scope`; store the result if it is an assignment.

    Never raises: every failure is returned as `EvalResult.fail(...)`.
    """
    try:
        stripped = line.strip()
        if not stripped:
            raise EmptyLineError("empty")

        name, raw_expr = split_assignment(strip_label(stripped))
        if name is not None and name.lower() in _reserved_unit_names():
            raise UnsafeExpressionError("unit names cannot be assigned")
        raw_expr, radix = split_radix_output(raw_expr)
        raw_expr, as_percent = split_percent_output(raw_expr)
        percent_ratio = is_percent_ratio(raw_expr)
        category_refs = parse_category_references(raw_expr)
        category_labels = tuple(ref.label for ref in category_refs)
        eval_scope = dict(scope)
        for index, ref in reversed(list(enumerate(category_refs))):
            key = f"_category_{index}"
            quantity = (
                category_lookup(ref.label)
                if category_lookup is not None
                else dimensionless(0.0)
            )
            eval_scope[key] = quantity
            raw_expr = raw_expr[:ref.start] + key + raw_expr[ref.end:]
        date_tokens: dict[str, str] = {}
        expr = normalize(raw_expr, date_tokens=date_tokens)
        # A line starting with a binary operator continues from the running
        # total: "- 4000" -> "$sum - 4000". Only in document context, where the
        # sum key is injected into scope; a bare engine call keeps unary math.
        sum_key = scope_key("sum")
        in_document = sum_key in scope
        if in_document and _LEADING_OP_RE.match(expr) is not None:
            expr = f"{sum_key} {expr}"
        # `continued` means "the running total is already folded into this
        # result", so the document layer replaces the total instead of adding to
        # it. True for both spellings: the implicit "- 4000" and an explicit
        # "$sum - 35%" — adding either back would count the total twice.
        continued = in_document and sum_key in expr
        known = {*eval_scope, *CONSTANTS, *FUNCTIONS, *UNITS, "_pct", "_time", "_to"}
        known.update(date_tokens)
        stripped_expr = strip_unknown_words(expr, known)
        expression = restore_date_tokens(stripped_expr.expr, date_tokens)
        tree = ast.parse(expression, mode="eval")
        referenced_names = _referenced_scope_names(tree, eval_scope)
        inline_names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        statistic_names = {scope_key(item): item for item in STATISTIC_VARS}
        used_statistics = inline_names.intersection(statistic_names)
        summary = bool(used_statistics or category_refs)
        direct_statistic = (
            next(iter(used_statistics))
            if len(used_statistics) == 1 and isinstance(tree.body, ast.Name)
            else None
        )
        if isinstance(tree.body, ast.Compare):
            if name is not None:
                raise UnsafeExpressionError("cannot assign a comparison")
            return _eval_compare(
                tree.body, eval_scope, uses_german_comparison(stripped), today
            )
        value = eval_node(tree.body, eval_scope, today)

        if isinstance(value, date):
            if name is not None:
                scope[name] = value
            return EvalResult(
                success=True,
                assigned_name=name,
                calendar_date=value,
                contributes_to_total=False,
                referenced_names=referenced_names,
            )
        if isinstance(value, CalendarOffset):
            if name is not None:
                scope[name] = value
            return EvalResult(
                success=True,
                assigned_name=name,
                calendar_offset=value,
                contributes_to_total=False,
                referenced_names=referenced_names,
            )

        if percent_ratio and value.dim != DIMLESS:
            raise ValueError("percent ratio requires a dimensionless result")

        if radix is not None:
            if value.dim != DIMLESS or value.mag != int(value.mag):
                raise ValueError("radix output requires a whole, dimensionless number")
            if name is not None:
                scope[name] = value
            result = EvalResult.from_radix(
                value,
                format_radix(int(value.mag), radix),
                name,
                continued=continued,
                summary=summary,
                statistic=statistic_names.get(direct_statistic) if direct_statistic else None,
                contributes_to_total=not percent_ratio,
            )
            return replace(
                result, referenced_names=referenced_names, category_references=category_labels
            )

        if as_percent:
            if value.dim != DIMLESS:
                raise ValueError("percent output requires a dimensionless number")
            if name is not None:
                scope[name] = value
            result = EvalResult.from_percent(
                value,
                assigned_name=name,
                continued=continued,
                summary=summary,
                statistic=statistic_names.get(direct_statistic) if direct_statistic else None,
                contributes_to_total=not percent_ratio,
            )
            return replace(
                result, referenced_names=referenced_names, category_references=category_labels
            )

        if name is not None:
            scope[name] = value
        if percent_ratio:
            result = EvalResult.from_percent_ratio(
                value,
                assigned_name=name,
                continued=continued,
                summary=summary,
                statistic=statistic_names.get(direct_statistic) if direct_statistic else None,
            )
            return replace(
                result, referenced_names=referenced_names, category_references=category_labels
            )
        result = EvalResult.from_quantity(
            value,
            assigned_name=name,
            continued=continued,
            unit_label=_unit_label(stripped_expr.dropped),
            summary=summary,
            statistic=statistic_names.get(direct_statistic) if direct_statistic else None,
        )
        return replace(
            result, referenced_names=referenced_names, category_references=category_labels
        )
    except EmptyLineError:
        return EvalResult.fail("empty")
    except ZeroDivisionError:
        return EvalResult.fail("division by zero")
    except SyntaxError:
        return EvalResult.fail("invalid expression")
    except (EngineError, ValueError, TypeError, OverflowError) as exc:
        return EvalResult.fail(str(exc))


def _unit_label(dropped: tuple[str, ...]) -> str | None:
    """The display-only unit word for a line, or None.

    Only a single distinct dropped word is a unit ("5 kg + 5 kg" -> "kg");
    mixed words ("1 apple + 2 orange") describe no shared quantity, so the
    result stays unlabelled rather than picking one arbitrarily.
    """
    distinct = set(dropped)
    return dropped[0] if len(distinct) == 1 else None


def _referenced_scope_names(tree: ast.Expression, scope: Scope) -> tuple[str, ...]:
    """List scope values read by the expression, in source order."""
    call_targets = {
        id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)
    }
    names = sorted(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Name)
            and id(node) not in call_targets
            and node.id in scope
        ),
        key=lambda node: (node.lineno, node.col_offset),
    )
    return tuple(dict.fromkeys(node.id for node in names))


def _reserved_unit_names() -> set[str]:
    """Return every unit identifier and accepted surface alias."""
    from .unit_words import UNIT_ALIASES

    return {
        *UNITS,
        *(word for word in UNIT_ALIASES if word.isidentifier()),
        *RELATIVE_DATE_NAMES,
        *CALENDAR_UNIT_ALIASES,
    }


def _eval_compare(
    node: ast.Compare, scope: Scope, german: bool, today: date | None = None
) -> EvalResult:
    """A top-level comparison ("a == b") -> localized true/false result.

    Only handled here, never in `eval_node`, so a Compare nested inside
    arithmetic or a call stays outside the whitelist and is rejected.
    """
    if len(node.ops) != 1:
        raise UnsafeExpressionError("chained comparisons are not supported")
    left = eval_node(node.left, scope, today)
    right = eval_node(node.comparators[0], scope, today)
    if not isinstance(left, Quantity) or not isinstance(right, Quantity):
        raise UnsafeExpressionError("date comparisons are not supported")
    truth = compare(type(node.ops[0]), left, right)
    true_text, false_text = BOOL_TEXT["de" if german else "en"]
    return EvalResult.from_bool(truth, true_text if truth else false_text)
