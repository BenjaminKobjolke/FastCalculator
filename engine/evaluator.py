"""Safe evaluation of a single calculator line.

Security model: we parse with the stdlib `ast` (never eval/exec) and hand the
tree to the whitelist walker in `walker.py`, which is the security boundary.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from datetime import date

from .comparison import compare
from .errors import EmptyLineError, EngineError, UnsafeExpressionError
from .evaluation_results import build_result
from .expression_preparation import prepare_expression
from .result import EvalResult
from .units import Quantity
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
        prepared = prepare_expression(line, scope, today, category_lookup)
        if isinstance(prepared.tree.body, ast.Compare):
            if prepared.assigned_name is not None:
                raise UnsafeExpressionError("cannot assign a comparison")
            return _eval_compare(prepared.tree.body, prepared.scope,
                                 prepared.german, prepared.today)
        value = eval_node(prepared.tree.body, prepared.scope, prepared.today)
        return build_result(prepared, value, scope)
    except EmptyLineError:
        return EvalResult.fail("empty")
    except ZeroDivisionError:
        return EvalResult.fail("division by zero")
    except SyntaxError:
        return EvalResult.fail("invalid expression")
    except (EngineError, ValueError, TypeError, OverflowError) as exc:
        return EvalResult.fail(str(exc))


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
