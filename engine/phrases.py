"""Rewrite percent phrases and split display-only percent output requests."""

from __future__ import annotations

import re

from engine.words import PERCENT_SUFFIX_WORDS, REVERSE_PERCENT_PHRASES

_AS_PERCENT_OF_RE = re.compile(r"(.+?)\s+as\s+a?\s*%\s+of\s+(.+)", re.IGNORECASE)
_PERCENT_AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%\s+(of|von|on|off)\s+(.+)", re.IGNORECASE)
_REVERSE_PERCENT_RE = re.compile(
    r"(?P<percent>\d+(?:\.\d+)?)\s*%\s+(?P<phrase>"
    + "|".join(
        re.escape(phrase).replace(r"\ ", r"\s+")
        for phrase in sorted(REVERSE_PERCENT_PHRASES, key=len, reverse=True)
    )
    + r")\s+(?P<amount>.+)",
    re.IGNORECASE,
)
_PERCENT_OUTPUT_RE = re.compile(
    r"\s+(?:in|to)\s+(?:%|"
    + "|".join(re.escape(word) for word in PERCENT_SUFFIX_WORDS)
    + r")\s*$",
    re.IGNORECASE,
)


def split_percent_output(expression: str) -> tuple[str, bool]:
    """Split a trailing ``in|to %`` or spelled percent output suffix."""
    match = _PERCENT_OUTPUT_RE.search(expression)
    if match is None:
        return expression, False
    return expression[: match.start()].rstrip(), True


def is_percent_ratio(expression: str) -> bool:
    """Whether the expression uses the display-only ``as % of`` phrase."""
    return _AS_PERCENT_OF_RE.search(expression) is not None


def rewrite_percent_phrases(expression: str) -> str:
    """Convert supported percent phrases to ordinary arithmetic."""
    reverse_match = _REVERSE_PERCENT_RE.search(expression)
    if reverse_match:
        percent, phrase, amount = reverse_match.groups()
        normalized_phrase = " ".join(phrase.lower().split())
        operation = REVERSE_PERCENT_PHRASES[normalized_phrase]
        if operation == "share":
            replacement = f"({amount}) / ({percent}%)"
        else:
            sign = "-" if operation == "discount" else "+"
            replacement = f"(({amount}) / (1 {sign} {percent}%))"
        return expression[: reverse_match.start()] + replacement + expression[reverse_match.end() :]

    match = _AS_PERCENT_OF_RE.search(expression)
    if match:
        before, after = match.groups()
        replacement = f"(100 * ({before}) / ({after}))"
        return expression[: match.start()] + replacement + expression[match.end() :]

    match = _PERCENT_AMOUNT_RE.search(expression)
    if not match:
        return expression

    percent, phrase, amount = match.groups()
    operation = phrase.lower()
    if operation in {"of", "von"}:
        replacement = f"({percent}% * ({amount}))"
    elif operation == "on":
        replacement = f"(({amount}) * (1 + {percent}%))"
    else:
        replacement = f"(({amount}) * (1 - {percent}%))"
    return expression[: match.start()] + replacement + expression[match.end() :]
