"""Shared quantity, conflict and display-label accumulation policy."""

from __future__ import annotations

import ast
from dataclasses import dataclass

from engine.errors import IncompatibleUnitsError
from engine.units import Quantity, apply_binop, dimensionless


@dataclass
class QuantityTotal:
    """Accumulate compatible quantities and expose only a shared display label."""

    _quantity: Quantity | None = None
    _conflicted: bool = False
    _display_label: str | None = None
    _label_initialized: bool = False
    _labels_conflict: bool = False

    @property
    def conflicted(self) -> bool:
        return self._conflicted

    @property
    def display_label(self) -> str | None:
        return None if self._labels_conflict else self._display_label

    @property
    def quantity(self) -> Quantity | None:
        if self._conflicted:
            return None
        return self._quantity or dimensionless(0.0)

    def add(self, quantity: Quantity, display_label: str | None = None) -> None:
        """Add one quantity, persisting dimension conflicts and label disagreement."""
        if self._conflicted:
            return
        if self._quantity is None:
            self._quantity = quantity
        else:
            try:
                self._quantity = apply_binop(ast.Add, self._quantity, quantity)
            except IncompatibleUnitsError:
                self._conflicted = True
                self._quantity = None
                return
        if not self._label_initialized:
            self._display_label = display_label
            self._label_initialized = True
        elif self._display_label != display_label:
            self._labels_conflict = True
