"""Qt-free eligibility, fill policy, and geometry for ratio result bars."""

from __future__ import annotations

import math
from dataclasses import dataclass

from engine import EvalResult

BAR_WIDTH_CHARS = 6
BAR_GAP_CHARS = 1
BAR_HEIGHT_EM = 0.32
BAR_MIN_HEIGHT_PX = 3
BAR_EDGE_PADDING_PX = 2


@dataclass(frozen=True)
class BarState:
    """Display state derived directly from one evaluated result."""

    fraction: float
    warning: bool


def bar_state(result: EvalResult) -> BarState | None:
    """Return a clamped fill state for successful finite ratio results only."""
    value = result.value
    if not result.success or result.kind != "percent_ratio" or value is None:
        return None
    if not math.isfinite(value):
        return None
    return BarState(
        fraction=max(0.0, min(value / 100.0, 1.0)),
        warning=value > 100.0,
    )


def preferred_gutter_width(char_width_px: int) -> int:
    """Width for a compact six-character bar, its gap, and edge padding."""
    return (BAR_WIDTH_CHARS + BAR_GAP_CHARS) * char_width_px + 2 * BAR_EDGE_PADDING_PX
