"""Pure, dependency-free expression engine for the calculator.

Public API:
    evaluate(line, scope) -> EvalResult
    EvalResult
    Scope  (type alias: dict[str, Quantity | date | CalendarOffset])
"""

from __future__ import annotations

from .evaluator import evaluate
from .result import EvalResult
from .walker import Scope

__all__ = ["evaluate", "EvalResult", "Scope"]
