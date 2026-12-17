"""Qt-free slash-command logic for the notepad.

Kept free of PySide6 so it is unit-testable without a display. The widget layer
(`gui/command_edit.py`) handles ghost text and keys; the window
(`gui/main_window.py`) performs the clipboard side effects.
"""

from __future__ import annotations

import os

from engine import EvalResult
from engine.inline import INLINE_VARS
from gui.result_formatting import Style, format_result, inherited_styles

PASTE_LAST_RESULT_COMMAND = "/paste-last-result"
WINDOW_ON_TOP_COMMAND = "/window-on-top"
WINDOW_BARS_COMMAND = "/window-bars"

COMMANDS: list[str] = [
    "/about",
    "/clear",
    "/copy",
    "/copy-last",
    "/currency-rates",
    "/exit",
    "/help",
    "/info",
    PASTE_LAST_RESULT_COMMAND,
    "/release-notes",
    "/round",
    "/window-opacity",
    WINDOW_ON_TOP_COMMAND,
    "/window-title",
    "/window-background-color",
    "/window-font-color",
    "/window-theme",
    "/window-margin",
    "/window-highlighting",
    "/window-number-color",
    "/window-operator-color",
    "/window-function-color",
    "/window-variable-color",
    "/window-inline-color",
    WINDOW_BARS_COMMAND,
]

# Inline `$`-variable tokens, autocompleted like commands but kept in the text.
INLINE_TOKENS: list[str] = [f"${name}" for name in INLINE_VARS]


def command_at(text: str, col: int) -> str | None:
    """The `/`- or `$`-token ending at `col`: from the last `/`/`$` of the
    trailing non-space run up to the cursor.

    Lets a command or `$sum` be recognised anywhere in a line, with (`105+ /pas`)
    or without (`81+/pas`) a space before it. A slash attached to an operand
    character is division or a unit separator and is rejected here. Dollar
    variable tokens retain their existing behavior.
    """
    head = text[:col]
    i = len(head)
    while i > 0 and not head[i - 1].isspace():
        i -= 1
    run = head[i:]
    start = max(run.rfind("/"), run.rfind("$"))
    if start != -1 and run[start] == "/" and i + start > 0:
        previous = head[i + start - 1]
        if previous.isalnum() or previous == "_" or previous in ")]}":
            return None
    return run[start:] if start != -1 else None


def suggest(prefix: str) -> list[str]:
    """Full completions that start with `prefix` (case-insensitive).

    `/`-prefixes match commands, `$`-prefixes match inline variables; anything
    else returns `[]`, so plain math lines never trigger suggestions.
    """
    p = prefix.strip().lower()
    if p.startswith("/"):
        return [c for c in COMMANDS if c.startswith(p)]
    if p.startswith("$"):
        return [v for v in INLINE_TOKENS if v.startswith(p)]
    return []


def common_prefix(matches: list[str]) -> str:
    """Longest string that every command in `matches` starts with (``""`` if
    empty). Single match -> the whole command, so completion still fills fully."""
    if not matches:
        return ""
    return os.path.commonprefix(matches)


def parse_command(line: str) -> str | None:
    """Return the command if `line` (trimmed) is exactly one, else None."""
    stripped = line.strip().lower()
    return stripped if stripped in COMMANDS else None


def parse_command_line(line: str) -> tuple[str, str] | None:
    """`(command, arg)` if `line`'s first token is a known command, else None.

    Handles argument-carrying commands (`/window-opacity 80`) that
    `parse_command` rejects because they are not an exact whole-line match. `arg`
    is the trimmed remainder (`""` when the command takes none)."""
    stripped = line.strip()
    if not stripped.startswith("/"):
        return None
    cmd, _, rest = stripped.partition(" ")
    cmd = cmd.lower()
    if cmd not in COMMANDS:
        return None
    return cmd, rest.strip()


def _styles_for(lines: list[str], styles: list[Style | None] | None) -> list[Style | None]:
    """Align a per-line inherited-style list with `lines`, or all-None if absent."""
    return styles if styles is not None else [None] * len(lines)


def build_copy_text(
    lines: list[str],
    results: list[EvalResult],
    styles: list[Style | None] | None = None,
    max_decimals: int | None = None,
) -> str:
    """Render non-empty, successful lines as `input = result`, newline-joined."""
    pairs = []
    for line, result, style in zip(lines, results, _styles_for(lines, styles), strict=False):
        text = line.strip()
        if not text or not result.displayable:
            continue
        # An assignment line ("price = 20") already shows its value; don't
        # append "= 20" a second time. Only bare expressions get the " = value".
        if result.assigned_name is not None:
            pairs.append(text)
        else:
            pairs.append(f"{text} = {format_result(result, line, style, max_decimals)}")
    return "\n".join(pairs)


def last_result_text(
    lines: list[str],
    results: list[EvalResult],
    styles: list[Style | None] | None = None,
    max_decimals: int | None = None,
) -> str:
    """Formatted value of the last successful result, or `""` if none."""
    triples = list(zip(lines, results, _styles_for(lines, styles), strict=False))
    for line, result, style in reversed(triples):
        if result.displayable:
            return format_result(result, line, style, max_decimals)
    return ""


def result_command_text(
    command: str,
    lines: list[str],
    results: list[EvalResult],
    max_decimals: int | None = None,
) -> str:
    """Text that `/copy`, `/copy-last` or `/paste-last-result` hands to the window."""
    styles = inherited_styles(lines, results)
    if command == "/copy":
        return build_copy_text(lines, results, styles, max_decimals)
    if command == PASTE_LAST_RESULT_COMMAND:
        last = next((result for result in reversed(results) if result.displayable), None)
        if last is not None and last.calendar_date is not None:
            # The localized display text is not valid input; the marked ISO form is.
            return f"@{last.calendar_date.isoformat()}"
    return last_result_text(lines, results, styles, max_decimals)
