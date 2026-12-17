"""Qt-free accumulator for the successful values in one document group."""

from __future__ import annotations

import ast
import statistics

from engine.currency import MIXED_MONEY
from engine.errors import CURRENCY_UNAVAILABLE, CurrencyUnavailableError, IncompatibleUnitsError
from engine.result import EvalResult
from engine.units import Quantity, apply_binop, dimensionless

_MIN_TOTAL_LINES = 2


class GroupStatistics:
    """Retain contributing line quantities and expose typed statistic values."""

    def __init__(self) -> None:
        self.samples: list[Quantity] = []
        self.labels: set[str] = set()
        self.incompatible = False

    def add(self, value: Quantity, label: str | None) -> None:
        if self.samples and value.dim != self.samples[0].dim:
            self.incompatible = True
        self.samples.append(value)
        if label:
            self.labels.add(label)
        else:
            self.labels.add("")

    def get(self, name: str) -> Quantity | None:
        if not self.samples:
            return None
        if name == "count":
            return dimensionless(float(len(self.samples)))
        if self.incompatible:
            if all(sample.dim.money == 1 for sample in self.samples):
                return MIXED_MONEY
            return None
        magnitudes = [sample.mag for sample in self.samples]
        if name == "min":
            return min(self.samples, key=lambda sample: sample.mag)
        if name == "max":
            return max(self.samples, key=lambda sample: sample.mag)
        mean = statistics.fmean(magnitudes)
        latest = self.samples[-1]
        if name == "avg":
            magnitude = mean
        elif name == "median":
            magnitude = statistics.median(magnitudes)
        elif name == "stdev":
            magnitude = statistics.pstdev(magnitudes)
        else:
            return None
        return Quantity(magnitude, latest.dim, latest.unit)

    @property
    def common_label(self) -> str | None:
        return next(iter(self.labels)) if len(self.labels) == 1 and "" not in self.labels else None


def add_to_total(total: Quantity, value: Quantity) -> Quantity:
    """Add a line to its group's total; another dimension restarts the total.

    Currencies that cannot be converted do not restart it: showing only the
    last currency would look like a real total.
    """
    try:
        return apply_binop(ast.Add, total, value)
    except CurrencyUnavailableError:
        return MIXED_MONEY
    except IncompatibleUnitsError:
        return value


def group_total_result(
    total: Quantity, contributing: int, labels: set[str], assigns: bool
) -> EvalResult:
    """Build the visible subtotal for a non-assignment group with two values."""
    if assigns or contributing < _MIN_TOTAL_LINES:
        return EvalResult.fail("empty")
    if total == MIXED_MONEY:
        return EvalResult.fail(CURRENCY_UNAVAILABLE)
    label = next(iter(labels)) if len(labels) == 1 else None
    return EvalResult.from_quantity(total, unit_label=label)
