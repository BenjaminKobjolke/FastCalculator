"""Engine-internal exceptions.

These NEVER leak to the GUI: `evaluate()` catches them and converts to an
`EvalResult.fail(...)`. Keeping them here documents the failure modes in one place.
"""

from __future__ import annotations


class EngineError(Exception):
    """Base for all engine-internal errors."""


class EmptyLineError(EngineError):
    """Line was blank after trimming."""


class UnsafeExpressionError(EngineError):
    """Expression contained a node type outside the whitelist."""


class UnknownNameError(EngineError):
    """A variable or constant name could not be resolved."""


class UnknownFunctionError(EngineError):
    """A function call referenced a name outside the whitelist."""


class IncompatibleUnitsError(EngineError):
    """An operation mixed quantities of incompatible dimensions (km + s)."""


# `EvalResult.error` text the GUI replaces with its localized rate hint.
CURRENCY_UNAVAILABLE = "currency unavailable"


class CurrencyUnavailableError(IncompatibleUnitsError):
    """A currency would have to be converted, but its rate is missing."""

    def __init__(self) -> None:
        super().__init__(CURRENCY_UNAVAILABLE)
