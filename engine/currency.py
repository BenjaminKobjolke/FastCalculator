"""Currency aliases and caller-owned rate quantities for the engine."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from .units import Dim, MONEY, Quantity, Unit, unit_quantity

# Surface words map to stable ISO codes.
CURRENCY_CODES: dict[str, str] = {
    "usd": "USD",
    "dollar": "USD",
    "dollars": "USD",
    "$": "USD",
    "eur": "EUR",
    "euro": "EUR",
    "euros": "EUR",
    "€": "EUR",
    "gbp": "GBP",
    "pound": "GBP",
    "pounds": "GBP",
    "£": "GBP",
    "jpy": "JPY",
    "yen": "JPY",
    "¥": "JPY",
    "bgn": "BGN",
    "chf": "CHF",
    "cad": "CAD",
    "aud": "AUD",
    "sek": "SEK",
    "nok": "NOK",
    "dkk": "DKK",
    "pln": "PLN",
    "czk": "CZK",
    "huf": "HUF",
    "ron": "RON",
    "isk": "ISK",
    "hrk": "HRK",
    "try": "TRY",
    "inr": "INR",
    "brl": "BRL",
    "cny": "CNY",
    "hkd": "HKD",
    "idr": "IDR",
    "ils": "ILS",
    "krw": "KRW",
    "mxn": "MXN",
    "myr": "MYR",
    "nzd": "NZD",
    "php": "PHP",
    "sgd": "SGD",
    "thb": "THB",
    "zar": "ZAR",
}

CURRENCY_SYMBOLS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
    "BGN": "BGN",
    "CHF": "CHF",
    "CAD": "CA$",
    "AUD": "A$",
    "SEK": "SEK",
    "NOK": "NOK",
    "DKK": "DKK",
    "PLN": "PLN",
    "CZK": "CZK",
    "HUF": "HUF",
    "RON": "RON",
    "ISK": "ISK",
    "HRK": "HRK",
    "TRY": "TRY",
    "INR": "₹",
    "BRL": "R$",
    "CNY": "CN¥",
    "HKD": "HK$",
    "IDR": "IDR",
    "ILS": "₪",
    "KRW": "₩",
    "MXN": "MX$",
    "MYR": "MYR",
    "NZD": "NZ$",
    "PHP": "₱",
    "SGD": "S$",
    "THB": "฿",
    "ZAR": "R",
}

_CURRENCY_ALIAS_TO_NAME: dict[str, str] = {
    word: f"_cur_{code.lower()}" for word, code in CURRENCY_CODES.items()
}

_CURRENCY_ALT = "|".join(re.escape(word) for word in sorted(CURRENCY_CODES, key=len, reverse=True))
_SUFFIX_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(" + _CURRENCY_ALT + r")(?![A-Za-z])", re.IGNORECASE
)
# "$900": a symbol glued in front of a number. "A$900" and "$900 cad" name another
# currency, so they stay unrewritten (an error) instead of becoming US dollars.
_PREFIX_RE = re.compile(
    r"(?<!\w)([$£€¥])(\d+(?:\.\d+)?)(?!\.?\d|\s*(?:" + _CURRENCY_ALT + r")(?![A-Za-z]))",
    re.IGNORECASE,
)

# Value of a group total whose lines use currencies that cannot be converted.
MIXED_MONEY = Quantity(0.0, Dim(money=1, currency="mixed"))


def currency_name(word: str) -> str | None:
    """Return the evaluator name for a currency alias, or None."""
    name = _CURRENCY_ALIAS_TO_NAME.get(word.lower())
    return "eur" if name == "_cur_eur" else name


def rewrite_currency_amounts(expression: str) -> str:
    """Rewrite "900 $" and "$900" to "(900 * _cur_usd)"."""
    expression = _PREFIX_RE.sub(
        lambda match: f"({match[2]} * {currency_name(match[1])})", expression
    )
    return _SUFFIX_RE.sub(
        lambda match: f"({match[1]} * {currency_name(match[2])})", expression
    )


def currency_scope(rates: Mapping[str, float]) -> dict[str, Quantity]:
    """Build currency units; an unpriced currency only adds up with itself."""
    scope = {
        f"_cur_{code.lower()}": _unit_quantity(code, 1.0, Dim(money=1, currency=code))
        for code in CURRENCY_SYMBOLS
        if code != "EUR"
    }
    for code, rate in rates.items():
        normalized = code.upper()
        if normalized not in CURRENCY_SYMBOLS:
            raise ValueError(f"unsupported currency code: {code}")
        if normalized == "EUR":
            continue
        if not math.isfinite(rate) or rate <= 0:
            raise ValueError(f"invalid currency rate: {code}")
        scope[f"_cur_{normalized.lower()}"] = _unit_quantity(normalized, 1 / rate, MONEY)
    return scope


def _unit_quantity(code: str, factor: float, dim: Dim) -> Quantity:
    return unit_quantity(Unit(CURRENCY_SYMBOLS[code], factor, dim, "money"))
