"""Typed, per-call state for whole-document evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from engine import EvalResult, Scope
from engine.dates import CalendarOffset
from engine.units import Quantity, dimensionless
from gui.category_sums import CategorySums
from gui.grand_total import CompletedGroupTotal
from gui.group_statistics import GroupStatistics


@dataclass
class GroupState:
    """Values that reset when a blank line closes the current group."""

    total: Quantity = field(default_factory=lambda: dimensionless(0.0))
    contributing: int = 0
    labels: set[str] = field(default_factory=set)
    assigns: bool = False
    statistics: GroupStatistics = field(default_factory=GroupStatistics)

    def reset(self) -> None:
        self.total = dimensionless(0.0)
        self.contributing = 0
        self.labels.clear()
        self.assigns = False
        self.statistics = GroupStatistics()


@dataclass
class DocumentState:
    """Mutable data owned by one evaluate_document invocation."""

    scope: Scope = field(default_factory=dict)
    results: list[EvalResult] = field(default_factory=list)
    previous: Quantity | date | CalendarOffset | None = None
    completed_total: CompletedGroupTotal = field(default_factory=CompletedGroupTotal)
    categories: CategorySums = field(default_factory=CategorySums)
    group: GroupState = field(default_factory=GroupState)
