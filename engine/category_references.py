"""Parse literal category arguments to document-level ``$sum`` references."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CategoryReference:
    """One literal category reference and its source span."""

    label: str
    start: int
    end: int


_CALL = re.compile(r"\$sum\s*\(", re.IGNORECASE)


def canonical_category(label: str) -> str:
    """Normalize edge whitespace and Unicode case for category matching."""
    return label.strip().casefold()


def _skip_whitespace(line: str, index: int) -> int:
    while index < len(line) and line[index].isspace():
        index += 1
    return index


def _quoted_label(line: str, index: int) -> tuple[str, int]:
    quote = line[index]
    index += 1
    chars: list[str] = []
    while index < len(line) and line[index] != quote:
        char = line[index]
        if char == "\\":
            index += 1
            if index >= len(line) or line[index] not in (quote, "\\"):
                raise ValueError("invalid category escape")
            char = line[index]
        if char in "\r\n":
            raise ValueError("invalid category sum")
        chars.append(char)
        index += 1
    if index >= len(line):
        raise ValueError("invalid category sum")
    return "".join(chars).strip(), index + 1


def _bare_label(line: str, index: int) -> tuple[str, int]:
    name = re.match(r"[A-Za-z_]\w*", line[index:])
    if name is None:
        raise ValueError("invalid category sum")
    label = name.group(0)
    return label, index + len(label)


def _parse_reference(line: str, start: int, index: int) -> CategoryReference:
    index = _skip_whitespace(line, index)
    if index >= len(line):
        raise ValueError("invalid category sum")
    label, index = (
        _quoted_label(line, index)
        if line[index] in "'\""
        else _bare_label(line, index)
    )
    index = _skip_whitespace(line, index)
    if not label or index >= len(line) or line[index] != ")":
        raise ValueError("invalid category sum")
    return CategoryReference(label, start, index + 1)


def parse_category_references(line: str) -> tuple[CategoryReference, ...]:
    """Return literal category calls; malformed calls raise ValueError."""
    refs: list[CategoryReference] = []
    position = 0
    while match := _CALL.search(line, position):
        ref = _parse_reference(line, match.start(), match.end())
        refs.append(ref)
        position = ref.end
    return tuple(refs)
