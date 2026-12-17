"""Qt-free accumulator for the successful values in one document group."""

from __future__ import annotations

import statistics

from engine.units import Quantity, dimensionless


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
