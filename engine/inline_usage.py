"""Classify whether a raw line's math reads a given inline `$`-variable."""

from __future__ import annotations

import re

from .functions import CONSTANTS, FUNCTIONS
from .inline import INLINE_VARS, scope_key
from .preprocess import normalize, split_assignment, strip_label, strip_unknown_words
from .radix import split_radix_output
from .units import UNITS

# The evaluator's scope-independent names, so a call's argument group
# ("sqrt($total)") is told apart from an annotation ("10 (memo $total)").
_KNOWN = {*CONSTANTS, *FUNCTIONS, *UNITS, "_pct", "_time", "_to", *map(scope_key, INLINE_VARS)}


def uses_inline_var(line: str, name: str) -> bool:
    """Whether the expression directly references one registered `$name` token.

    Labels, assignment targets and trailing parenthesized annotations are
    removed first so display-only text cannot make a calculation a readout.
    """
    _, expression = split_assignment(strip_label(line.strip()))
    expression, _ = split_radix_output(expression)
    try:
        expression = normalize(expression)
    except ValueError:  # a malformed radix literal: the line has no valid math
        return False
    expression = strip_unknown_words(expression, _KNOWN).expr
    return re.search(rf"\b{re.escape(scope_key(name))}\b", expression) is not None
