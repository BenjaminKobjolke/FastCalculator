"""Color themes and hex validation (Qt-free so it stays unit-testable).

Data-only, like `engine/words.py`: extend by adding a `THEMES` entry. The GUI
(`gui/main_window.py`) turns a `Theme` into a stylesheet.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


@dataclass(frozen=True)
class ResultBarPalette:
    """Neutral track/border plus the preset progress and overspend colors."""

    track: str
    border: str
    fill: str
    warning: str = "#ffb86c"


@dataclass(frozen=True)
class Theme:
    """A pane color pair plus a syntax palette, all `#rgb`/`#rrggbb` hex.

    `number`/`operator`/`function`/`variable`/`inline` tint the notepad tokens
    (see `gui/syntax.CATEGORIES`) and default to the Dracula accents. `inline` is
    the `$`-variable color; each preset uses its palette's orange/yellow accent.
    """

    background: str
    foreground: str
    number: str = "#bd93f9"
    operator: str = "#ff79c6"
    function: str = "#8be9fd"
    variable: str = "#50fa7b"
    inline: str = "#ffb86c"
    result_bars: ResultBarPalette = ResultBarPalette(
        track="#424450", border="#71737d", fill="#ffb86c", warning="#ffc857"
    )


THEMES: dict[str, Theme] = {
    "dracula": Theme(
        "#282a36", "#f8f8f2", "#bd93f9", "#ff79c6", "#8be9fd", "#50fa7b", "#ffb86c",
        ResultBarPalette("#424450", "#71737d", "#ffb86c", "#ffc857"),
    ),
    "nord": Theme(
        "#2e3440", "#d8dee9", "#b48ead", "#81a1c1", "#88c0d0", "#a3be8c", "#ebcb8b",
        ResultBarPalette("#454b56", "#737985", "#ebcb8b", "#ffb86c"),
    ),
    "monokai": Theme(
        "#272822", "#f8f8f2", "#ae81ff", "#f92672", "#66d9ef", "#a6e22e", "#fd971f",
        ResultBarPalette("#41413c", "#74746d", "#fd971f", "#ffd166"),
    ),
    "solarized-dark": Theme(
        "#002b36", "#839496", "#6c71c4", "#d33682", "#268bd2", "#2aa198", "#b58900",
        ResultBarPalette("#24434a", "#587178", "#b58900", "#ffc857"),
    ),
    "solarized-light": Theme(
        "#fdf6e3", "#657b83", "#6c71c4", "#d33682", "#268bd2", "#2aa198", "#b58900",
        ResultBarPalette("#ece5d2", "#a9a28f", "#7d6200", "#a84d00"),
    ),
}


def syntax_colors(theme: Theme) -> dict[str, str]:
    """A `category -> hex` map for the highlighter (keys match `syntax.CATEGORIES`)."""
    return {
        "number": theme.number,
        "operator": theme.operator,
        "function": theme.function,
        "variable": theme.variable,
        "inline": theme.inline,
    }


def is_valid_hex(color: str) -> bool:
    """True if `color` is a `#rgb` or `#rrggbb` hex string (whitespace ignored)."""
    return bool(_HEX.match(color.strip()))


def theme_names() -> list[str]:
    """Preset theme names, in registration order."""
    return list(THEMES)


def effective_result_bar_palette(
    background: str, palette: ResultBarPalette
) -> ResultBarPalette:
    """Adjust bar colors so the track and fills stay distinct on this pane."""
    bg = background.strip() if is_valid_hex(background) else THEMES["dracula"].background
    track = _contrast_adjust(palette.track, bg, 3.0)
    border = _contrast_adjust(palette.border, bg, 3.0)
    fill = _contrast_adjust(palette.fill, track, 3.0)
    warning = _contrast_adjust(palette.warning, track, 3.0)
    return ResultBarPalette(track, border, fill, warning)


def color_contrast(first: str, second: str) -> float:
    """Relative luminance contrast ratio for two valid hex colors."""
    first_luminance = _luminance(first)
    second_luminance = _luminance(second)
    lighter, darker = sorted((first_luminance, second_luminance), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _contrast_adjust(color: str, background: str, minimum: float) -> str:
    source = _rgb(color)
    candidates: list[tuple[float, str]] = []
    for target in ((0, 0, 0), (255, 255, 255)):
        for step in range(101):
            ratio = step / 100
            mixed = tuple(round(a + (b - a) * ratio) for a, b in zip(source, target, strict=True))
            candidate = "#" + "".join(f"{part:02x}" for part in mixed)
            if color_contrast(candidate, background) >= minimum:
                candidates.append((ratio, candidate))
                break
    return min(candidates, default=(1.0, "#ffffff"), key=lambda item: item[0])[1]


def _luminance(color: str) -> float:
    channels = [part / 255 for part in _rgb(color)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _rgb(color: str) -> tuple[int, int, int]:
    value = color.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    return (
        int(value[0:2], 16),
        int(value[2:4], 16),
        int(value[4:6], 16),
    )
