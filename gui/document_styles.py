"""Per-call inheritance of decimal and grouping styles across a document."""

from __future__ import annotations

import re
from collections.abc import Sequence

from engine import EvalResult
from engine.category_references import canonical_category, parse_category_references
from engine.inline import scope_key
from engine.inline_usage import uses_inline_var
from engine.line_syntax import split_label_and_expression
from engine.numbers import expand_magnitudes, grouping_separator, strip_grouping
from engine.preprocess import has_inline_var, starts_with_binary_op
from gui.number_style import PLAIN_STYLE as _PLAIN_STYLE
from gui.number_style import Style
from gui.number_style import merge_style as _merge_style

_INPUT_DECIMAL_RE = re.compile(r"\d+([.,])(\d+)")
_RATE_SUFFIX_RE = re.compile(r"\s*(?:%(?!\s*\d)|percent\b|prozent\b)", re.IGNORECASE)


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
        effective = _line_style(
            line, input_style, result, blank, total_readout, results,
            result.referenced_names if result is not None else (),
            assignment_styles,
            current,
            completed,
            previous,
            category_styles,
            category_order,
        )
        styles.append(effective if effective is not None and effective.places is not None else None)

        previous = _record_line_result(result, effective, assignment_styles, previous)

        if blank:
            if current_has_counted_style:
                completed = _merge_style(completed, current_counted)
            current = _PLAIN_STYLE
            current_counted = _PLAIN_STYLE
            current_has_counted_style = False
            continue
        current, current_counted, current_has_counted_style = _advance_group(
            line, index, input_style, effective, total_readout, results,
            current, current_counted, current_has_counted_style,
            category_styles, category_order,
        )
    return styles


def _line_style(
    line: str, input_style: Style, result: EvalResult | None, blank: bool,
    total_readout: bool, results: Sequence[EvalResult] | None,
    names: tuple[str, ...], assignments: dict[str, Style | None], current: Style,
    completed: Style, previous: Style | None, category_styles: dict[str, Style],
    category_order: dict[str, int],
) -> Style | None:
    source = _referenced_style(names, assignments, current, completed, previous)
    if result is not None:
        source = _category_source_style(result, source, category_styles, category_order)
    if input_style.places is not None or source is not None:
        return input_style if input_style.places is not None else source
    if blank:
        return current
    if results is None and (has_inline_var(line) or starts_with_binary_op(line)):
        return completed if total_readout else current
    if result is not None and not result.referenced_names:
        if total_readout:
            return completed
        if has_inline_var(line) or starts_with_binary_op(line):
            return current
    return None


def _category_source_style(
    result: EvalResult, source: Style | None, styles: dict[str, Style],
    order: dict[str, int],
) -> Style | None:
    categories = sorted(result.category_references,
                        key=lambda category: order.get(canonical_category(category), -1))
    for category in categories:
        found = styles.get(canonical_category(category))
        if found is not None:
            source = found if source is None else _merge_style(source, found)
    return source


def _record_line_result(
    result: EvalResult | None, effective: Style | None,
    assignments: dict[str, Style | None], previous: Style | None,
) -> Style | None:
    style = effective if effective is not None and effective.places is not None else None
    if result is not None and result.success:
        if result.assigned_name is not None:
            assignments[result.assigned_name] = style
        if result.quantity is not None:
            previous = style
    return previous


def _advance_group(
    line: str, index: int, input_style: Style, effective: Style | None,
    total_readout: bool, results: Sequence[EvalResult] | None,
    current: Style, counted: Style, has_counted: bool,
    category_styles: dict[str, Style], category_order: dict[str, int],
) -> tuple[Style, Style, bool]:
    if input_style.places is not None and not total_readout:
        current = _merge_style(current, input_style)
    style = effective if effective is not None else _PLAIN_STYLE
    if _is_counted_contributor(index, total_readout, results) and style.places is not None:
        current = _merge_style(current, style)
        counted = _merge_style(counted, style)
        label, _ = split_label_and_expression(line)
        if label:
            key = canonical_category(label)
            category_order.setdefault(key, index)
            category_styles[key] = (
                style if key not in category_styles else _merge_style(category_styles[key], style)
            )
        return current, counted, True
    return current, counted, has_counted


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




