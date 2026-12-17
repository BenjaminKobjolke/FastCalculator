"""Qt-free result formatting and document style inheritance."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

from engine import EvalResult
from engine.units import CALENDAR_DAY
from gui.date_formatting import format_calendar_days, format_calendar_offset, format_date
from engine.inline import scope_key
from engine.inline_usage import uses_inline_var
from engine.numbers import expand_magnitudes, grouping_separator, strip_grouping
from engine.preprocess import has_inline_var, starts_with_binary_op
from engine.category_references import canonical_category, parse_category_references
from engine.line_syntax import split_label_and_expression


class Style(NamedTuple):
    """How a line writes numbers, so its result can be written the same way."""

    sep: str
    places: int | None
    grouped: bool


_PLAIN_STYLE = Style(".", None, False)
_INPUT_DECIMAL_RE = re.compile(r"\d+([.,])(\d+)")
_RATE_SUFFIX_RE = re.compile(r"\s*(?:%(?!\s*\d)|percent\b|prozent\b)", re.IGNORECASE)
_THOUSANDS_RE = re.compile(r"(?<=\d)(?=(?:\d{3})+$)")


def inherited_styles(
    lines: list[str], results: Sequence[EvalResult] | None = None
) -> list[Style | None]:
    """Resolve effective decimal styles for each line in document order.

    Group styles serve aggregate readouts; variable assignments and `$prev`
    keep the effective style of the successful result they refer to.
    """
    styles: list[Style | None] = []
    assignment_styles: dict[str, Style | None] = {}
    category_styles: dict[str, Style] = {}
    category_order: dict[str, int] = {}
    current = _PLAIN_STYLE
    current_counted = _PLAIN_STYLE
    current_has_counted_style = False
    completed = _PLAIN_STYLE
    previous: Style | None = None
    for index, line in enumerate(lines):
        input_style = _input_decimal_style(line)
        if "@" in line:
            input_style = _PLAIN_STYLE
        blank = not line.strip()
        total_readout = uses_inline_var(line, "total")
        result = results[index] if results is not None and index < len(results) else None
        if result is not None and result.kind == "percent":
            input_style = _PLAIN_STYLE
        source_style = _referenced_style(
            result.referenced_names if result is not None else (),
            assignment_styles,
            current,
            completed,
            previous,
        )
        if result is not None and result.category_references:
            ordered_categories = sorted(
                result.category_references,
                key=lambda category: category_order.get(canonical_category(category), -1),
            )
            for category in ordered_categories:
                category_style = category_styles.get(canonical_category(category))
                if category_style is not None:
                    source_style = (
                        category_style
                        if source_style is None
                        else _merge_style(source_style, category_style)
                    )
        effective = input_style if input_style.places is not None else source_style
        if input_style.places is None and source_style is None:
            if blank:
                effective = current
            elif results is None and (has_inline_var(line) or starts_with_binary_op(line)):
                effective = completed if total_readout else current
            elif result is not None and not result.referenced_names:
                if total_readout:
                    effective = completed
                elif has_inline_var(line) or starts_with_binary_op(line):
                    effective = current
        styles.append(effective if effective is not None and effective.places is not None else None)

        effective_result_style = effective if effective is not None else _PLAIN_STYLE
        if result is not None and result.success and result.assigned_name is not None:
            assignment_styles[result.assigned_name] = (
                effective if effective is not None and effective.places is not None else None
            )
        if result is not None and result.success and result.quantity is not None:
            previous = effective if effective is not None and effective.places is not None else None

        if blank:
            if current_has_counted_style:
                completed = _merge_style(completed, current_counted)
            current = _PLAIN_STYLE
            current_counted = _PLAIN_STYLE
            current_has_counted_style = False
            continue
        if input_style.places is not None and not total_readout:
            current = _merge_style(current, input_style)
        if _is_counted_contributor(index, total_readout, results):
            if effective_result_style.places is not None:
                current = _merge_style(current, effective_result_style)
                current_counted = _merge_style(current_counted, effective_result_style)
                current_has_counted_style = True
                label, _ = split_label_and_expression(line)
                if label:
                    key = canonical_category(label)
                    category_order.setdefault(key, index)
                    category_styles[key] = (
                        effective_result_style
                        if key not in category_styles
                        else _merge_style(category_styles[key], effective_result_style)
                    )
    return styles


def _referenced_style(
    names: tuple[str, ...],
    assignments: dict[str, Style | None],
    current: Style,
    completed: Style,
    previous: Style | None,
) -> Style | None:
    """Merge source styles in expression order; plain values do not erase style."""
    resolved: Style | None = None
    for name in names:
        if name == scope_key("prev"):
            source = previous
        elif name == scope_key("total"):
            source = completed
        elif name.startswith("_inline_"):
            source = current
        else:
            source = assignments.get(name)
        if source is not None and source.places is not None:
            resolved = source if resolved is None else _merge_style(resolved, source)
    return resolved


def _is_counted_contributor(
    index: int, total_readout: bool, results: Sequence[EvalResult] | None
) -> bool:
    if total_readout or results is None or index >= len(results):
        return False
    result = results[index]
    return (
        result.success
        and result.quantity is not None
        and not result.summary
        and result.contributes_to_total
    )


def _merge_style(existing: Style, latest: Style) -> Style:
    """Keep the latest explicit separator and maximum decimal-place count."""
    if latest.places is None:
        return existing
    return Style(latest.sep, max(existing.places or 0, latest.places), latest.grouped)


def format_result(
    result: EvalResult,
    line: str | None = None,
    inherited: Style | None = None,
    max_decimals: int | None = None,
) -> str:
    """Render a result; percent output mirrors its separator, not decimal places."""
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
