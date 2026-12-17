"""Unit tests for `$` inline-variable tokens in `gui/commands.py`."""

from __future__ import annotations

from gui.commands import command_at, suggest


def test_suggest_inline_variable() -> None:
    assert suggest("$") == [
        "$sum",
        "$prev",
        "$avg",
        "$min",
        "$max",
        "$count",
        "$median",
        "$stdev",
        "$total",
    ]
    assert suggest("$su") == ["$sum"]
    assert suggest("$SUM") == ["$sum"]  # case-insensitive


def test_suggest_unknown_inline_variable_is_empty() -> None:
    assert suggest("$foo") == []


def test_command_at_dollar_token_mid_expression() -> None:
    assert command_at("Rabatt: $su", len("Rabatt: $su")) == "$su"
    assert command_at("2000 + $sum", len("2000 + $sum")) == "$sum"


def test_command_at_dollar_no_space_before() -> None:
    assert command_at("2000+$su", len("2000+$su")) == "$su"
