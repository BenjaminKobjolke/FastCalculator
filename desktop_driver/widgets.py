"""Typed snapshots and widget-directed actions for the live calculator window."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QPointF
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QTextBrowser, QWidget

from engine.result import EvalResult
from gui.main_window import MainWindow
from desktop_driver.protocol import ProtocolError, VALID_CHORDS


@dataclass(frozen=True, slots=True)
class DisplayRow:
    number: int
    input_text: str
    result_text: str
    result: EvalResult


@dataclass(frozen=True, slots=True)
class MainSnapshot:
    input_text: str
    result_text: str
    rows: tuple[DisplayRow, ...]


@dataclass(frozen=True, slots=True)
class WindowState:
    ready: bool
    backend: str
    visible: bool
    width: int
    height: int
    on_top: bool
    on_top_flag: bool
    saved_on_top: bool
    currency_enabled: bool
    effective_date: str


@dataclass(frozen=True, slots=True)
class CaptureResult:
    path: str
    width: int
    height: int
    backend: str


def capture_widget(window: MainWindow, target: str, path: str, *, backend: str) -> CaptureResult:
    """Render an owned window to a PNG after pending layout and paint events."""
    if target == "main":
        widget: QWidget = window
    elif target == "help":
        if window._help is None or not window._help.isVisible():
            raise RuntimeError("help window is not open")
        widget = window._help
    else:
        raise ProtocolError("invalid screenshot target")
    output = Path(path).expanduser().resolve()
    if not output.parent.is_dir():
        raise RuntimeError("screenshot directory does not exist")
    QApplication.processEvents()
    image = widget.grab().toImage()
    if image.isNull() or not image.save(str(output), "PNG"):
        raise RuntimeError("screenshot capture failed")
    return CaptureResult(str(output), image.width(), image.height(), backend)


def read_main(window: MainWindow) -> MainSnapshot:
    """Return exact input/result text and aligned existing evaluation metadata."""
    input_text = window._input.toPlainText()
    result_text = window._results.toPlainText()
    input_rows = input_text.split("\n")
    result_rows = result_text.split("\n")
    results = window._results.results
    if len(input_rows) != len(result_rows) or len(input_rows) != len(results):
        raise RuntimeError("displayed input, result text, and metadata rows do not align")
    rows = tuple(
        DisplayRow(index + 1, source, rendered, results[index])
        for index, (source, rendered) in enumerate(zip(input_rows, result_rows, strict=True))
    )
    return MainSnapshot(input_text, result_text, rows)


def read_state(window: MainWindow, *, backend: str, today: date) -> WindowState:
    """Read current window flags and saved preferences from the isolated settings."""
    flags = window.windowFlags()
    saved = bool(QSettings().value("window/on_top", False, type=bool))
    return WindowState(
        ready=True,
        backend=backend,
        visible=window.isVisible(),
        width=window.width(),
        height=window.height(),
        on_top=window.is_on_top,
        on_top_flag=bool(flags & Qt.WindowType.WindowStaysOnTopHint),
        saved_on_top=saved,
        currency_enabled=window._currency.enabled,
        effective_date=today.isoformat(),
    )


def type_text(window: MainWindow, text: str) -> None:
    """Insert text at the cursor, routing each newline through Return handling."""
    for part_index, part in enumerate(text.split("\n")):
        if part:
            window._input.insertPlainText(part)
        if part_index < text.count("\n"):
            event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return,
                              Qt.KeyboardModifier.NoModifier)
            from PySide6.QtWidgets import QApplication

            QApplication.sendEvent(window._input, event)
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()


def submit_command(window: MainWindow, command: str) -> None:
    """Append and submit a slash command using CommandEdit's normal Return path."""
    cursor = window._input.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    if cursor.position() and not window._input.toPlainText().endswith("\n"):
        cursor.insertText("\n")
    cursor.insertText(command)
    window._input.setTextCursor(cursor)
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return,
                      Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window._input, event)
    QApplication.processEvents()


def _target_widget(window: MainWindow, target: str) -> QWidget:
    if target == "input":
        return window._input
    if target == "help":
        help_window = window._help
        if help_window is None or not help_window.isVisible():
            raise RuntimeError("help window is not open")
        return help_window._browser
    raise ProtocolError("invalid widget target")


def send_key(window: MainWindow, target: str, chord: str) -> None:
    """Send one allowlisted key chord directly to an owned widget."""
    if target not in {"input", "help"}:
        raise ProtocolError("invalid key target")
    if chord not in VALID_CHORDS:
        raise ProtocolError("invalid key chord")
    widget = _target_widget(window, target)
    key, modifiers = _key_event_parts(chord)
    QApplication.sendEvent(widget, QKeyEvent(QKeyEvent.Type.KeyPress, key, modifiers))
    QApplication.sendEvent(widget, QKeyEvent(QKeyEvent.Type.KeyRelease, key, modifiers))
    QApplication.processEvents()


def _key_event_parts(chord: str) -> tuple[Qt.Key, Qt.KeyboardModifier]:
    pieces = chord.split("+")
    key_name = pieces[-1]
    key_names = {"Return": Qt.Key.Key_Return, "Enter": Qt.Key.Key_Enter,
                 "Tab": Qt.Key.Key_Tab, "Escape": Qt.Key.Key_Escape,
                 "Up": Qt.Key.Key_Up, "Down": Qt.Key.Key_Down,
                 "Left": Qt.Key.Key_Left, "Right": Qt.Key.Key_Right,
                 "Home": Qt.Key.Key_Home, "End": Qt.Key.Key_End,
                 "PageUp": Qt.Key.Key_PageUp, "PageDown": Qt.Key.Key_PageDown,
                 "A": Qt.Key.Key_A, "C": Qt.Key.Key_C, "V": Qt.Key.Key_V,
                 "X": Qt.Key.Key_X, "Z": Qt.Key.Key_Z, "Y": Qt.Key.Key_Y}
    modifier = Qt.KeyboardModifier.NoModifier
    if "Ctrl" in pieces:
        modifier |= Qt.KeyboardModifier.ControlModifier
    if "Shift" in pieces:
        modifier |= Qt.KeyboardModifier.ShiftModifier
    return key_names[key_name], modifier


def click_widget(window: MainWindow, target: str, x: int, y: int) -> None:
    """Click an owned widget using local coordinates, never desktop input."""
    if target not in {"input", "help"}:
        raise ProtocolError("invalid click target")
    widget = _target_widget(window, target)
    if not (0 <= x < widget.width() and 0 <= y < widget.height()):
        raise ProtocolError("click coordinates are outside the target")
    if isinstance(widget, QTextBrowser):
        widget.setOpenExternalLinks(False)
        widget.setOpenLinks(False)
    point = QPointF(x, y)
    event = QMouseEvent(QMouseEvent.Type.MouseButtonPress, point, Qt.MouseButton.LeftButton,
                        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)
    event = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, point, Qt.MouseButton.LeftButton,
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)
    QApplication.processEvents()


def read_help(window: MainWindow) -> str:
    """Read the rendered plain text from the active help browser."""
    help_window = window._help
    if help_window is None or not help_window.isVisible():
        raise RuntimeError("help window is not open")
    return help_window._browser.toPlainText()
