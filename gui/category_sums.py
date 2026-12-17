"""Document-local category quantities accumulated from labeled rows."""

from __future__ import annotations

from engine.category_references import canonical_category
from engine.errors import IncompatibleUnitsError
from engine.units import Quantity, dimensionless
from gui.quantity_total import QuantityTotal

CATEGORY_UNIT_CONFLICT = "category-unit-conflict"


class CategorySums:
    """Keep labeled quantities across blank lines for category lookups."""

    def __init__(self) -> None:
        self._totals: dict[str, QuantityTotal] = {}

    def lookup(self, label: str) -> Quantity:
        key = canonical_category(label)
        total = self._totals.get(key)
        if total is not None and total.conflicted:
            raise IncompatibleUnitsError(CATEGORY_UNIT_CONFLICT)
        return total.quantity if total is not None else dimensionless(0.0)

    def display_label(self, label: str) -> str | None:
        """Return the common display-only label among matching source rows."""
        total = self._totals.get(canonical_category(label))
        return total.display_label if total is not None and not total.conflicted else None

    def add(
        self, label: str, quantity: Quantity, display_label: str | None = None
    ) -> None:
        key = canonical_category(label)
        self._totals.setdefault(key, QuantityTotal()).add(quantity, display_label)
