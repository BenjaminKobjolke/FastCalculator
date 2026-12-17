"""Document-local total of quantities from completed groups."""

from __future__ import annotations

from engine.units import Quantity
from gui.quantity_total import QuantityTotal

TOTAL_UNIT_CONFLICT = "grand-total-unit-conflict"


class CompletedGroupTotal:
    """Keep the completed-group API over the shared quantity accumulator."""

    def __init__(self) -> None:
        self._total = QuantityTotal()

    @property
    def conflicted(self) -> bool:
        return self._total.conflicted

    @property
    def display_label(self) -> str | None:
        return self._total.display_label

    @property
    def quantity(self) -> Quantity | None:
        return self._total.quantity

    def add_group(self, quantity: Quantity, display_label: str | None) -> None:
        """Add a closed nonempty group's final quantity and shared label."""
        self._total.add(quantity, display_label)
