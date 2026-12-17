"""CommandEdit-to-MainWindow tests for window chrome commands."""

from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Iterator
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import gui.currency_prefs
import gui.main_window
import gui.window_appearance
import gui.window_prefs
from gui.i18n import set_language
from gui.main_window import MainWindow


@pytest.fixture
def main_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[QApplication, MainWindow, QSettings]]:
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.clear()
    settings.setValue("currency/download", False)
    settings.sync()
    for module in (
        gui.main_window,
        gui.currency_prefs,
        gui.window_appearance,
        gui.window_prefs,
    ):
        monkeypatch.setattr(module, "QSettings", lambda: settings)
    window = MainWindow()
    try:
        yield app, window, settings
    finally:
        window._save_timer.stop()
        window.close()
        app.processEvents()


def _enter(window: MainWindow, app: QApplication, line: str) -> None:
    window._input.setPlainText(line)
    cursor = window._input.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    window._input.setTextCursor(cursor)
    QTest.keyClick(window._input, Qt.Key.Key_Return)
    app.processEvents()


def test_bare_and_argument_commands_dispatch_and_remove_the_line(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, settings = main_window

    _enter(window, app, "/window-on-top")
    assert window.is_on_top
    assert settings.value("window/on_top", type=bool) is True
    assert window._input.toPlainText() == ""

    _enter(window, app, "/window-on-top off")
    assert not window.is_on_top
    assert settings.value("window/on_top", type=bool) is False
    assert window._input.toPlainText() == ""


def test_bare_command_inside_math_line_preserves_the_expression(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, _ = main_window

    _enter(window, app, "3 + /window-on-top")

    assert window.is_on_top
    assert window._input.toPlainText() == "3 + "


def test_on_top_preference_restores_after_recreating_main_window(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, settings = main_window
    _enter(window, app, "/window-on-top on")
    window._save_timer.stop()
    window.close()

    restored = MainWindow()
    try:
        assert restored.is_on_top
        assert settings.value("window/on_top", type=bool) is True
        assert not restored.isVisible()
    finally:
        restored._save_timer.stop()
        restored.close()


@pytest.mark.parametrize(
    ("language", "hint"),
    [
        ("en", "Completed groups have incompatible units"),
        ("de", "Abgeschlossene Gruppen haben inkompatible Einheiten"),
    ],
)
def test_total_unit_conflict_is_localized_in_the_results_pane(
    main_window: tuple[QApplication, MainWindow, QSettings], language: str, hint: str
) -> None:
    _, window, _ = main_window
    set_language(language)
    try:
        window._input.setPlainText("5 km\n\n20 min\n\n$total")
        rows = window._results.toPlainText().split("\n")
        assert rows[-1] == hint
    finally:
        set_language("en")


def test_native_windows_topmost_keeps_caption_and_resize_styles(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, settings = main_window
    if sys.platform != "win32" or app.platformName().lower() != "windows":
        pytest.skip("native HWND styles require the Windows Qt platform")

    from ctypes import wintypes

    user32 = ctypes.windll.user32
    get_long = user32.GetWindowLongPtrW
    get_long.argtypes = [wintypes.HWND, ctypes.c_int]
    get_long.restype = ctypes.c_ssize_t

    def styles(target: MainWindow) -> tuple[int, int]:
        hwnd = int(target.winId())
        return get_long(hwnd, -20), get_long(hwnd, -16)

    window.show()
    app.processEvents()
    window._chrome.set_on_top("on")
    window._chrome.toggle_title()
    app.processEvents()
    extended, normal = styles(window)
    assert extended & 0x00000008  # WS_EX_TOPMOST
    assert normal & 0x00C00000  # WS_CAPTION
    assert normal & 0x00040000  # WS_THICKFRAME

    window._chrome.set_on_top("off")
    extended, _ = styles(window)
    assert not extended & 0x00000008
    window._chrome.set_on_top("on")
    window._save_timer.stop()
    window.close()
    restored = MainWindow()
    try:
        restored.show()
        app.processEvents()
        extended, normal = styles(restored)
        assert extended & 0x00000008
        assert normal & 0x00C00000
        assert normal & 0x00040000
        assert settings.value("window/on_top", type=bool) is True
    finally:
        restored._save_timer.stop()
        restored.close()
