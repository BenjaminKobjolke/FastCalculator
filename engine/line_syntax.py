"""Parse labels and assignments from one calculator line."""

from __future__ import annotations

import re

# The lambda guard leaves lambda expressions for the evaluator's security checks.
_LABEL_RE = re.compile(
    r"^\s*(?!lambda\b)[^:]*[A-Za-z][^:]*"
    r"(?:(?<!\d):|(?<=\d):(?=\s))\s*(.+)$"
)
_ASSIGNMENT_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(.+)$")


def split_label_and_expression(line: str) -> tuple[str | None, str]:
    """Return a leading label and expression while preserving the old grammar."""
    match = _LABEL_RE.match(line)
    if match is None:
        return None, line
    prefix = line[: match.start(1)].strip().rstrip(":").strip()
    return prefix or None, match.group(1)


def strip_label(line: str) -> str:
    """Drop a leading ``Label:`` prefix from a calculator line."""
    return split_label_and_expression(line)[1]


def split_assignment(line: str) -> tuple[str | None, str]:
    """Return the assigned name and expression, leaving comparisons untouched."""
    match = _ASSIGNMENT_RE.match(line)
    if match is not None and not match.group(2).startswith("="):
        return match.group(1), match.group(2)
    return None, line
