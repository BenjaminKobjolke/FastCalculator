"""Qt-free result formatting and document style inheritance."""

from __future__ import annotations

import re
from gui.number_style import PLAIN_STYLE as _PLAIN_STYLE, Style

from engine import EvalResult
from engine.units import CALENDAR_DAY
from gui.date_formatting import format_calendar_days, format_calendar_offset, format_date
from engine.numbers import expand_magnitudes, grouping_separator, strip_grouping
from engine.category_references import parse_category_references
from engine.line_syntax import split_label_and_expression


_INPUT_DECIMAL_RE = re.compile(r"\d+([.,])(\d+)")
_RATE_SUFFIX_RE = re.compile(r"\s*(?:%(?!\s*\d)|percent\b|prozent\b)", re.IGNORECASE)
_THOUSANDS_RE = re.compile(r"(?<=\d)(?=(?:\d{3})+$)")


def format_result(
    result: EvalResult,
    line: str | None = None,
    inherited: Style | None = None,
    max_decimals: int | None = None,
) -> str:
    """Render a result; percent output mirrors its separator, not decimal places."""
    special = _format_special_result(result, line, inherited, max_decimals)
    if special is not None:
        return special
    return _format_numeric_result(result, line, inherited, max_decimals)


def _format_special_result(
    result: EvalResult,
    line: str | None,
    inherited: Style | None,
    max_decimals: int | None,
) -> str | None:
    if not result.success:
        return ""
    if result.calendar_date is not None:
        return format_date(result.calendar_date)
    if result.calendar_offset is not None:
        return format_calendar_offset(result.calendar_offset)
    if result.value is None:
        return ""
    if result.quantity is not None and result.quantity.dim == CALENDAR_DAY:
        return format_calendar_days(result.value)
    if result.kind == "bool":
        return result.text or ""
    if result.kind == "radix":
        return result.text or ""
    if result.kind == "percent":
        sep = _input_decimal_style(line).sep if line else "."
        return _plain_number(result.value, max_decimals).replace(".", sep) + "%"
    if result.kind == "time":
        return _format_hms(result.value)
    if result.kind == "pace":
        return f"{_format_mmss(result.value)} {result.unit}"
    if result.kind in ("distance", "speed", "mass"):
        return f"{_format_quantity(result.value, line, inherited)} {result.unit}"


def _format_numeric_result(
    result: EvalResult,
    line: str | None,
    inherited: Style | None,
    max_decimals: int | None,
) -> str:
    if result.value is None:
        return ""
    style = _input_decimal_style(line) if line else _PLAIN_STYLE
    if style.places is None and inherited is not None:
        style = inherited
    places = style.places
    if places is not None and max_decimals is not None:
        places = min(places, max_decimals)
    if places is None:
        number = _plain_number(result.value, max_decimals)
        number = number.replace(".", style.sep)
    else:
        number = f"{result.value:.{places}f}".replace(".", style.sep)
    number = _grouped(number, style)
    if result.kind == "percent_ratio":
        return f"{number}%"
    return f"{number} {result.unit}" if result.unit is not None else number


def _plain_number(value: float, max_decimals: int | None) -> str:
    """Format a natural-width number, optionally trimming it to a decimal cap."""
    if max_decimals is None:
        return _format_number(value)
    return _format_capped(value, max_decimals)


def _input_decimal_style(line: str | None) -> Style:
    if not line:
        return _PLAIN_STYLE
    _, expression = split_label_and_expression(line)
    try:
        references = parse_category_references(expression)
    except ValueError:
        references = ()
    for index, reference in reversed(list(enumerate(references))):
        expression = (
            expression[: reference.start]
            + f"_category_literal_{index}"
            + expression[reference.end :]
        )
    text = expand_magnitudes(strip_grouping(expression))
    decimals = list(_INPUT_DECIMAL_RE.finditer(text))
    amounts = [match for match in decimals if not _RATE_SUFFIX_RE.match(text, match.end())]
    places = max((len(match.group(2)) for match in amounts), default=None)
    group_sep = grouping_separator(line)
    if group_sep is not None:
        return Style("," if group_sep == "." else ".", places, True)
    styled = amounts or decimals
    return Style(styled[0].group(1) if styled else ".", places, False)


def _format_hms(seconds: float) -> str:
    total = round(seconds)
    sign = "-" if total < 0 else ""
    hours, rem = divmod(abs(total), 3600)
    minutes, secs = divmod(rem, 60)
    text = f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"
    return sign + text


def _format_mmss(seconds: float) -> str:
    total = round(seconds)
    minutes, secs = divmod(abs(total), 60)
    return ("-" if total < 0 else "") + f"{minutes}:{secs:02d}"


def _format_quantity(value: float, line: str | None, inherited: Style | None) -> str:
    style = _input_decimal_style(line)
    if style.places is None and inherited is not None:
        style = inherited
    return _grouped(f"{value:.4g}".replace(".", style.sep), style)


def _grouped(number: str, style: Style) -> str:
    if not style.grouped or "e" in number:
        return number
    head, _, fraction = number.partition(style.sep)
    head = _THOUSANDS_RE.sub("." if style.sep == "," else ",", head)
    return f"{head}{style.sep}{fraction}" if fraction else head


def _format_capped(value: float, max_decimals: int) -> str:
    text = f"{value:.{max_decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _format_number(value: float) -> str:
    if value == int(value) and abs(value) < 1e16:
        return str(int(value))
    return f"{value:.10g}"


# Preserve established import sites while keeping style state in its own module.
from gui.document_styles import inherited_styles  # noqa: E402

