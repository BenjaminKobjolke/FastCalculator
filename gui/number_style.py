"""Shared numeric display style primitives."""

from __future__ import annotations

from typing import NamedTuple


class Style(NamedTuple):
    """How a line writes numbers, so its result can be written the same way."""

    sep: str
    places: int | None
    grouped: bool


PLAIN_STYLE = Style(".", None, False)


def merge_style(existing: Style, latest: Style) -> Style:
    """Keep the latest explicit separator and maximum decimal-place count."""
    if latest.places is None:
        return existing
    return Style(latest.sep, max(existing.places or 0, latest.places), latest.grouped)
