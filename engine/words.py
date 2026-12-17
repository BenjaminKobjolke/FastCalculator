"""Data-only word-operator maps (English + German).

Pure data, no logic. Extend by adding entries. The preprocessing step in
`preprocess.py` builds a longest-match-first regex from these keys, so a
multi-word phrase like "divided by" wins over the single word "over".
"""

from __future__ import annotations

# Natural-language operator words -> math symbol.
# `^` is later rewritten to `**` (Python ast reads `^` as bitwise XOR).
WORD_OPERATORS: dict[str, str] = {
    # multiply
    "multiplied by": "*",
    "times": "*",
    "mal": "*",
    # add
    "plus": "+",
    "add": "+",
    # subtract
    "minus": "-",
    "less": "-",
    # divide
    "divided by": "/",
    "geteilt durch": "/",
    "durch": "/",
    "over": "/",
    # power
    "to the power of": "^",
    "hoch": "^",
    # compare (equality; other comparisons are symbol-only: != < > <= >=)
    "equals": "==",
    "ist gleich": "==",
    # modulo
    "modulo": "%",
    "mod": "%",
}

# Words whose meaning as operators depends on following a postfix percentage.
PERCENT_WORDS: tuple[str, ...] = ("of", "on", "off", "von")

# Reverse percentage connective phrases -> operation used to recover the base.
REVERSE_PERCENT_PHRASES: dict[str, str] = {
    "off what is": "discount",
    "on what is": "increase",
    "of what is": "share",
    "rabatt auf was ist": "discount",
    "auf was ist": "increase",
    "von was ist": "share",
}

# Spelled-out percent sign, read as `%` only right after a number ("10 percent").
PERCENT_SUFFIX_WORDS: tuple[str, ...] = ("percent", "prozent")

# Scale words read as part of the number before them ("500k", "2 Millionen").
# Lowercase keys match in any case; "M" matches only uppercase, because "m" is metres.
MAGNITUDE_WORDS: dict[str, int] = {
    "k": 10**3,
    "thousand": 10**3,
    "thousands": 10**3,
    "tausend": 10**3,
    "M": 10**6,
    "million": 10**6,
    "millions": 10**6,
    "millionen": 10**6,
    "mio": 10**6,
    "mio.": 10**6,
    "bn": 10**9,
    "billion": 10**9,
    "billions": 10**9,
    "milliarde": 10**9,
    "milliarden": 10**9,
    "mrd": 10**9,
    "mrd.": 10**9,
}

# Localized true/false words for comparison results. The evaluator picks the
# language from the input line ("ist gleich" -> German), see `preprocess.
# uses_german_comparison`.
BOOL_TEXT: dict[str, tuple[str, str]] = {
    "en": ("true", "false"),
    "de": ("wahr", "falsch"),
}
