"""The whitelist walker: turns a parsed expression tree into a value.

This is the security boundary that makes running user text safe. Only the node
types handled here produce a value; anything else — attribute access, subscripts,
lambdas, comprehensions, dunder tricks — is rejected.

Values flow as `Quantity` (see `units.py`): plain numbers are dimensionless
quantities, unit words resolve like constants, and all arithmetic goes through
`units.apply_binop`. Units never become strings, so the whitelist is unchanged.
"""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Callable
from datetime import date, timedelta

from .currency import MIXED_MONEY
from .dates import CalendarOffset, day_offset, month_offset, shift_date
from .errors import (
    CurrencyUnavailableError,
    UnknownFunctionError,
    UnknownNameError,
    UnsafeExpressionError,
)
from .functions import CONSTANTS, FUNCTIONS
from .units import (
    CALENDAR_DAY,
    DIMLESS,
    TIME,
    UNITS,
    Quantity,
    apply_binop,
    convert,
    dimensionless,
    require_number,
    unit_quantity,
)

Value = Quantity | date | CalendarOffset
Scope = dict[str, Value]

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def eval_node(node: ast.AST, scope: Scope, today: date | None = None) -> Value:
    """Evaluate one whitelisted node; every other node type is rejected."""
    if isinstance(node, ast.Constant):
        return _eval_constant(node)

    if isinstance(node, ast.BinOp):
        return _eval_binop(node, scope, today)

    if isinstance(node, ast.UnaryOp):
        return _eval_unary(node, scope, today)

    if isinstance(node, ast.Name):
        return _eval_name(node, scope)

    if isinstance(node, ast.Call):
        return _eval_call(node, scope, today)

    raise UnsafeExpressionError("unsupported expression")


def _eval_constant(node: ast.Constant) -> Quantity:
    if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
        raise UnsafeExpressionError("only numbers are allowed")
    return dimensionless(float(node.value))


def _eval_unary(node: ast.UnaryOp, scope: Scope, today: date | None) -> Value:
    unary = _UNARY_OPS.get(type(node.op))
    if unary is None:
        raise UnsafeExpressionError("unsupported operator")
    value = eval_node(node.operand, scope, today)
    if isinstance(value, CalendarOffset):
        return -value if unary is operator.neg else value
    if not isinstance(value, Quantity):
        raise UnsafeExpressionError("unsupported date operation")
    return Quantity(unary(value.mag), value.dim, value.unit, value.percent)


def _eval_name(node: ast.Name, scope: Scope) -> Value:
    match = re.fullmatch(r"_date_(\d{4})_(\d{2})_(\d{2})", node.id)
    if match:
        return date(*(int(part) for part in match.groups()))
    if node.id == "_relative":
        raise UnsafeExpressionError("relative date requires a supplied date")
    if node.id in scope:
        value = scope[node.id]
        if value == MIXED_MONEY:
            raise CurrencyUnavailableError
        if isinstance(value, (Quantity, date, CalendarOffset)):
            return value
        return dimensionless(value)
    if node.id in CONSTANTS:
        return dimensionless(CONSTANTS[node.id])
    if node.id in UNITS:
        return unit_quantity(UNITS[node.id])
    if node.id.startswith("_cur_"):
        raise CurrencyUnavailableError
    raise UnknownNameError(f"unknown name: {node.id}")


def _eval_binop(node: ast.BinOp, scope: Scope, today: date | None) -> Value:
    left = eval_node(node.left, scope, today)
    right = eval_node(node.right, scope, today)
    op = type(node.op)
    result = _eval_date_arithmetic(left, right, op)
    if result is not None:
        return result
    if isinstance(left, Quantity) and isinstance(right, Quantity):
        return apply_binop(op, left, right)
    raise ValueError("unsupported date operation")


def _eval_date_arithmetic(left: Value, right: Value, op: type[ast.operator]) -> Value | None:
    if isinstance(left, date):
        offset = _as_day_shift(right) if op in (ast.Add, ast.Sub) else None
        if offset is not None:
            return _shift_date(left, offset if op is ast.Add else -offset)
        if isinstance(right, date) and op is ast.Sub:
            return Quantity(float((left - right).days), CALENDAR_DAY, UNITS["day"])
    if op is ast.Add and isinstance(right, date):
        offset = _as_day_shift(left)
        if offset is not None:
            return _shift_date(right, offset)
    return _eval_offset_arithmetic(left, right, op)


def _shift_date(value: date, offset: CalendarOffset) -> date:
    shifted = shift_date(value, offset)
    if shifted is None:
        raise ValueError("date out of range")
    return shifted


def _eval_offset_arithmetic(left: Value, right: Value, op: type[ast.operator]) -> Value | None:
    if not isinstance(left, CalendarOffset) and not isinstance(right, CalendarOffset):
        return None
    left_offset = _as_day_shift(left)
    right_offset = _as_day_shift(right)
    if left_offset is None or right_offset is None:
        raise ValueError("unsupported date operation")
    if op is ast.Add:
        return left_offset + right_offset
    if op is ast.Sub:
        return left_offset - right_offset
    raise ValueError("unsupported date operation")


def _as_day_shift(value: Value) -> CalendarOffset | None:
    """The calendar offset a date can be shifted by, or None for other values."""
    if isinstance(value, CalendarOffset):
        return value
    if isinstance(value, Quantity) and value.dim == CALENDAR_DAY:
        if value.mag != int(value.mag):
            raise ValueError("date shifts require whole days")
        return CalendarOffset(days=int(value.mag))
    return None


def _eval_call(node: ast.Call, scope: Scope, today: date | None = None) -> Value:
    if not isinstance(node.func, ast.Name):
        raise UnsafeExpressionError("unsupported call")
    if node.keywords:
        raise UnsafeExpressionError("keyword arguments are not allowed")
    name = node.func.id
    if name in {"_date", "_relative", "_invalid_date", "_calendar_day", "_calendar_month"}:
        return _eval_calendar_call(name, node.args, scope, today)
    if name in {"_pct", "_time", "_to"}:
        return _eval_internal_call(name, node.args, scope, today)
    return _eval_function_call(name, node.args, scope, today)

def _eval_calendar_call(
    name: str, args: list[ast.expr], scope: Scope, today: date | None
) -> Value:
    if name == "_date":
        if len(args) != 3:
            raise UnsafeExpressionError("date takes three fields")
        fields = [_number_arg(arg, scope, today) for arg in args]
        if any(value != int(value) for value in fields):
            raise ValueError("date fields must be whole numbers")
        return date(*(int(value) for value in fields))
    if name == "_relative":
        if len(args) != 1 or today is None:
            raise UnsafeExpressionError("relative date requires a supplied date")
        return today + timedelta(days=int(_number_arg(args[0], scope, today)))
    if name == "_invalid_date":
        raise ValueError("invalid marked date")
    if len(args) != 2:
        raise UnsafeExpressionError("calendar offset takes two values")
    amount, scale = (_number_arg(arg, scope, today) for arg in args)
    factory = day_offset if name == "_calendar_day" else month_offset
    return factory(amount, int(scale))


def _eval_internal_call(
    name: str, args: list[ast.expr], scope: Scope, today: date | None
) -> Value:
    if name == "_pct":
        if len(args) != 1:
            raise UnsafeExpressionError("percent takes one value")
        return Quantity(_number_arg(args[0], scope, today) / 100.0, DIMLESS, percent=True)
    if name == "_time":
        if len(args) != 1:
            raise UnsafeExpressionError("time takes one value")
        return Quantity(_number_arg(args[0], scope, today), TIME)
    if len(args) != 2:
            raise UnsafeExpressionError("conversion takes two values")
    left = eval_node(args[0], scope, today)
    right = eval_node(args[1], scope, today)
    if not isinstance(left, Quantity) or not isinstance(right, Quantity):
            raise UnsafeExpressionError("conversion requires quantities")
    return convert(left, right)


def _eval_function_call(
    name: str, args: list[ast.expr], scope: Scope, today: date | None
) -> Quantity:
    func = FUNCTIONS.get(name)
    if func is None:
        raise UnknownFunctionError(f"unknown function: {name}")
    values = [eval_node(arg, scope, today) for arg in args]
    if any(not isinstance(value, Quantity) for value in values):
        raise UnsafeExpressionError("functions require plain numbers")
    args = [require_number(value) for value in values]
    return dimensionless(func(*args))


def _number_arg(node: ast.AST, scope: Scope, today: date | None = None) -> float:
    """Evaluate an argument that must be a plain number (percent/time literal)."""
    value = eval_node(node, scope, today)
    if not isinstance(value, Quantity):
        raise UnsafeExpressionError("functions require plain numbers")
    return require_number(value)
