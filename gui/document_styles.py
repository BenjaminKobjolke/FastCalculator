"""Per-call inheritance of decimal and grouping styles across a document."""

from __future__ import annotations
from collections.abc import Sequence
from engine import EvalResult
from engine.inline import scope_key
from engine.inline_usage import uses_inline_var
from engine.numbers import expand_magnitudes, grouping_separator, strip_grouping
from engine.preprocess import has_inline_var, starts_with_binary_op
from engine.category_references import canonical_category
from engine.line_syntax import split_label_and_expression
from gui.number_style import PLAIN_STYLE as _PLAIN_STYLE, Style, merge_style as _merge_style
from gui.result_formatting import _input_decimal_style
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




