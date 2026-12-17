"""Reverse natural-language percent phrases."""

from __future__ import annotations

import pytest

from engine import evaluate
from engine.phrases import rewrite_percent_phrases


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("20% off what is 1000", 1250),
        ("20% on what is 1200", 1000),
        ("20% of what is 50", 250),
        ("20% Rabatt auf was ist 1000", 1250),
        ("20% auf was ist 1200", 1000),
        ("20% von was ist 50", 250),
        ("12,5% off what is 87,5", 100),
        ("12,5 Prozent von was ist 12,5", 100),
        ("20% of what is 40 + 10", 250),
        (" 20 % OFF   WHAT IS 1000 ", 1250),
    ],
)
def test_reverse_percent_phrases(line: str, value: float) -> None:
    result = evaluate(line, {})
    assert result.success, result.error
    assert result.value == pytest.approx(value)


@pytest.mark.parametrize(
    ("line", "rewritten"),
    [
        ("20% off what is 1000", "((1000) / (1 - 20%))"),
        ("20% on what is 1200", "((1200) / (1 + 20%))"),
        ("20% of what is 50", "(50) / (20%)"),
        ("20% of 50", "(20% * (50))"),
    ],
)
def test_reverse_rewrite_precedes_forward_rewrite(line: str, rewritten: str) -> None:
    assert rewrite_percent_phrases(line) == rewritten


@pytest.mark.parametrize(
    ("line", "value", "kind", "unit"),
    [
        ("20% off what is 100 km", 125, "distance", "km"),
        ("20% on what is 1200 kg", 1000, "mass", "kg"),
        ("20% off what is 1000 eur", 1250, "money", "€"),
    ],
)
def test_reverse_percent_preserves_quantity(line: str, value: float, kind: str, unit: str) -> None:
    result = evaluate(line, {})
    assert result.success, result.error
    assert result.value == pytest.approx(value)
    assert (result.kind, result.unit) == (kind, unit)


@pytest.mark.parametrize(
    "line", ["100% off what is 1000", "0% of what is 50", "100% off what is 0"]
)
def test_reverse_percent_zero_denominators_fail(line: str) -> None:
    result = evaluate(line, {})
    assert not result.success
    assert result.error == "division by zero"


def test_reverse_percent_assignment_uses_existing_scope() -> None:
    scope: dict[str, object] = {}
    assert evaluate("amount = 50", scope).success
    result = evaluate("base = 20% of what is amount", scope)
    assert result.success and result.value == 250
    assert evaluate("base", scope).value == 250


@pytest.mark.parametrize("line", ["20% off what is", "20% von was ist", "20% of what is [1]"])
def test_incomplete_or_unsafe_reverse_phrase_is_rejected(line: str) -> None:
    assert not evaluate(line, {}).success
