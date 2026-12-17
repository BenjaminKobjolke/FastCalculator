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


def parse_category_references(line: str) -> tuple[CategoryReference, ...]:
    """Return literal category calls; malformed calls raise ValueError."""
    refs: list[CategoryReference] = []
    position = 0
    while match := _CALL.search(line, position):
        start = match.start()
        index = match.end()
        while index < len(line) and line[index].isspace():
            index += 1
        if index >= len(line):
            raise ValueError("invalid category sum")
        if line[index] in "'\"":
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
            index += 1
            label = "".join(chars).strip()
            while index < len(line) and line[index].isspace():
                index += 1
        else:
            name = re.match(r"[A-Za-z_]\w*", line[index:])
            if name is None:
                raise ValueError("invalid category sum")
            label = name.group(0)
            index += len(label)
            while index < len(line) and line[index].isspace():
                index += 1
        if not label or index >= len(line) or line[index] != ")":
            raise ValueError("invalid category sum")
        end = index + 1
        refs.append(CategoryReference(label, start, end))
        position = end
    return tuple(refs)
