"""Document-local category quantities accumulated from labeled rows."""

from __future__ import annotations

import ast

from engine.category_references import canonical_category
from engine.errors import IncompatibleUnitsError
from engine.units import Quantity, apply_binop, dimensionless

CATEGORY_UNIT_CONFLICT = "category-unit-conflict"


class CategorySums:
    """Keep labeled quantities across blank lines for category lookups."""

    def __init__(self) -> None:
        self._quantities: dict[str, Quantity] = {}
        self._conflicts: set[str] = set()

    def lookup(self, label: str) -> Quantity:
        key = canonical_category(label)
        if key in self._conflicts:
            raise IncompatibleUnitsError(CATEGORY_UNIT_CONFLICT)
        return self._quantities.get(key, dimensionless(0.0))

    def add(self, label: str, quantity: Quantity) -> None:
        key = canonical_category(label)
        if key in self._conflicts:
            return
        previous = self._quantities.get(key)
        if previous is None:
            self._quantities[key] = quantity
            return
        try:
            self._quantities[key] = apply_binop(ast.Add, previous, quantity)
        except IncompatibleUnitsError:
            self._conflicts.add(key)
            self._quantities.pop(key, None)
