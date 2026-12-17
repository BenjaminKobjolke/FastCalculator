"""Document-local total of quantities from completed groups."""

from __future__ import annotations

import ast
from dataclasses import dataclass

from engine.errors import IncompatibleUnitsError
from engine.units import Quantity, apply_binop, dimensionless

TOTAL_UNIT_CONFLICT = "grand-total-unit-conflict"


@dataclass
class CompletedGroupTotal:
    """Accumulate each completed group once and remember unit incompatibility."""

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

    def add_group(self, quantity: Quantity, display_label: str | None) -> None:
        """Add a closed nonempty group's final quantity and shared label."""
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
