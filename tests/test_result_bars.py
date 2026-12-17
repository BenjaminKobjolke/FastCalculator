"""Policy for percentage-result bars, independent of Qt rendering."""

from __future__ import annotations

import math

import pytest

from engine import EvalResult
from gui.result_bars import bar_state


@pytest.mark.parametrize(
    ("value", "fraction", "warning"),
    [
        (0.0, 0.0, False),
        (-40.0, 0.0, False),
        (35.8875, 0.358875, False),
        (100.0, 1.0, False),
        (125.0, 1.0, True),
        (100.001, 1.0, True),
    ],
)
def test_percent_ratio_uses_raw_value_for_fill_and_warning(
    value: float, fraction: float, warning: bool
) -> None:
    state = bar_state(EvalResult(success=True, value=value, kind="percent_ratio"))

    assert state is not None
    assert state.fraction == pytest.approx(fraction)
    assert state.warning is warning


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_ratio_has_no_bar(value: float) -> None:
    assert bar_state(EvalResult(success=True, value=value, kind="percent_ratio")) is None


@pytest.mark.parametrize(
    "result",
    [
        EvalResult.fail("bad"),
        EvalResult(success=True, kind="percent_ratio"),
        EvalResult(success=True, value=20.0),
        EvalResult(success=True, value=20.0, kind="percent"),
        EvalResult(success=True, value=20.0, kind="radix"),
    ],
)
def test_only_successful_finite_percent_ratio_rows_get_bars(result: EvalResult) -> None:
    assert bar_state(result) is None
