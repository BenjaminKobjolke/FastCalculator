"""Unit tests for the Qt-free theme/color data (`gui/themes.py`)."""

from __future__ import annotations

import pytest

from gui.themes import (
    THEMES,
    ResultBarPalette,
    Theme,
    color_contrast,
    effective_result_bar_palette,
    is_valid_hex,
    syntax_colors,
    theme_names,
)


def test_dracula_colors() -> None:
    assert THEMES["dracula"] == Theme("#282a36", "#f8f8f2")


def test_theme_names_lists_all() -> None:
    names = theme_names()
    assert "nord" in names
    assert "solarized-light" in names
    assert names == list(THEMES)


def test_is_valid_hex_accepts_six_and_three_digit() -> None:
    assert is_valid_hex("#282a36")
    assert is_valid_hex("#abc")
    assert is_valid_hex("  #FFF  ")


def test_syntax_colors_includes_inline() -> None:
    colors = syntax_colors(THEMES["dracula"])
    assert colors["inline"] == "#ffb86c"
    assert set(colors) == {"number", "operator", "function", "variable", "inline"}


def test_every_theme_sets_a_valid_inline_color() -> None:
    for theme in THEMES.values():
        assert is_valid_hex(theme.inline)


def test_every_theme_has_a_complete_typed_result_bar_palette() -> None:
    assert all(isinstance(theme.result_bars, ResultBarPalette) for theme in THEMES.values())
    for theme in THEMES.values():
        palette = theme.result_bars
        assert all(
            is_valid_hex(color)
            for color in (palette.track, palette.border, palette.fill, palette.warning)
        )
        assert palette.warning != palette.fill


@pytest.mark.parametrize("theme", list(THEMES.values()))
def test_effective_palette_keeps_meaningful_colors_distinct(theme: Theme) -> None:
    palette = effective_result_bar_palette(theme.background, theme.result_bars)

    assert color_contrast(palette.track, theme.background) >= 3.0
    assert color_contrast(palette.border, theme.background) >= 3.0
    assert color_contrast(palette.fill, palette.track) >= 3.0
    assert color_contrast(palette.warning, palette.track) >= 3.0


def test_is_valid_hex_rejects_bad() -> None:
    assert not is_valid_hex("282a36")  # missing #
    assert not is_valid_hex("#12")  # wrong length
    assert not is_valid_hex("red")  # named color
    assert not is_valid_hex("")
    assert not is_valid_hex("#gggggg")  # non-hex digits
