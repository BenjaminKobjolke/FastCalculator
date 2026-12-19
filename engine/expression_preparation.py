"""Parse and prepare a calculator line before evaluation."""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from .category_references import CategoryReference, parse_category_references
from .date_preprocess import restore_date_tokens
from .dates import CALENDAR_UNIT_ALIASES, RELATIVE_DATE_NAMES
from .errors import EmptyLineError, UnsafeExpressionError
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
from .radix import split_radix_output
from .units import UNITS, Quantity, dimensionless
from .walker import Scope


@dataclass(frozen=True)
class PreparedExpression:
    assigned_name: str | None
    radix: str | None
    as_percent: bool
    percent_ratio: bool
    category_references: tuple[CategoryReference, ...]
    category_labels: tuple[str, ...]
    scope: Scope
    tree: ast.Expression
    referenced_names: tuple[str, ...]
    continued: bool
    summary: bool
    direct_statistic: str | None
    statistic_names: dict[str, str]
    dropped_words: tuple[str, ...]
    german: bool
    today: date | None


def prepare_expression(
    line: str,
    scope: Scope,
    today: date | None,
    category_lookup: Callable[[str], Quantity] | None,
) -> PreparedExpression:
    stripped = line.strip()
    if not stripped:
        raise EmptyLineError("empty")
    name, raw_expr = split_assignment(strip_label(stripped))
    if name is not None and name.lower() in _reserved_unit_names():
        raise UnsafeExpressionError("unit names cannot be assigned")
    raw_expr, radix = split_radix_output(raw_expr)
    raw_expr, as_percent = split_percent_output(raw_expr)
    percent_ratio = is_percent_ratio(raw_expr)
    references = parse_category_references(raw_expr)
    labels = tuple(ref.label for ref in references)
    eval_scope = dict(scope)
    for index, ref in reversed(list(enumerate(references))):
        eval_scope[f"_category_{index}"] = (
            category_lookup(ref.label) if category_lookup is not None else dimensionless(0.0)
        )
        raw_expr = raw_expr[:ref.start] + f"_category_{index}" + raw_expr[ref.end:]
    date_tokens: dict[str, str] = {}
    expr = normalize(raw_expr, date_tokens=date_tokens)
    sum_key = scope_key("sum")
    in_document = sum_key in scope
    if in_document and _LEADING_OP_RE.match(expr) is not None:
        expr = f"{sum_key} {expr}"
    continued = in_document and sum_key in expr
    known = {*eval_scope, *CONSTANTS, *FUNCTIONS, *UNITS, "_pct", "_time", "_to"}
    known.update(date_tokens)
    stripped_expr = strip_unknown_words(expr, known)
    expression = restore_date_tokens(stripped_expr.expr, date_tokens)
    tree = ast.parse(expression, mode="eval")
    referenced = _referenced_scope_names(tree, eval_scope)
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    statistic_names = {scope_key(item): item for item in STATISTIC_VARS}
    used = names.intersection(statistic_names)
    direct = next(iter(used)) if len(used) == 1 and isinstance(tree.body, ast.Name) else None
    return PreparedExpression(
        name, radix, as_percent, percent_ratio, references, labels, eval_scope, tree,
        referenced, continued, bool(used or references), direct, statistic_names,
        stripped_expr.dropped, uses_german_comparison(stripped), today,
    )


def _referenced_scope_names(tree: ast.Expression, scope: Scope) -> tuple[str, ...]:
    targets = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    nodes = sorted(
        (node for node in ast.walk(tree) if isinstance(node, ast.Name)
         and id(node) not in targets and node.id in scope),
        key=lambda node: (node.lineno, node.col_offset),
    )
    return tuple(dict.fromkeys(node.id for node in nodes))


def _reserved_unit_names() -> set[str]:
    from .unit_words import UNIT_ALIASES

    return {*UNITS, *(word for word in UNIT_ALIASES if word.isidentifier()),
            *RELATIVE_DATE_NAMES, *CALENDAR_UNIT_ALIASES}
