"""CommandEdit-to-MainWindow tests for window chrome commands."""

from __future__ import annotations

import ctypes
import sys
from datetime import date
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import gui.main_window
from gui.i18n import set_language
from gui.main_window import MainWindow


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


def test_paste_last_date_uses_canonical_marked_iso_text(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, _ = main_window
    window._input.setPlainText("@2027-03-01")
    window._input.moveCursor(window._input.textCursor().MoveOperation.End)

    window._run_command("/paste-last-result")

    assert window._input.toPlainText() == "@2027-03-01@2027-03-01"


def test_date_refresh_recalculates_without_changing_editor_state(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, _ = main_window
    window._input.setPlainText("today")
    cursor = window._input.textCursor()
    cursor.setPosition(2)
    window._input.setTextCursor(cursor)
    window._input.document().setModified(True)
    text = window._input.toPlainText()

    window._refresh_for_date(gui.main_window.date(2026, 12, 18))

    assert window._results.document().firstBlock().text() == "Fri, 2026-12-18"
    assert window._input.toPlainText() == text
    assert window._input.textCursor().position() == 2
    assert window._input.document().isModified()
    assert window._date_refresh._last_evaluated == gui.main_window.date(2026, 12, 18)


def test_injected_date_is_shared_by_edits_polling_activation_and_paste(
    main_window: tuple[QApplication, MainWindow, QSettings], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, _ = main_window
    current = [date(2027, 3, 1)]
    window = MainWindow(date_provider=lambda: current[0])
    try:
        assert window._results.toPlainText() == ""
        window._input.setPlainText("today")
        assert window._results.document().firstBlock().text() == "Mon, 2027-03-01"

        current[0] = date(2027, 3, 2)
        window._date_refresh.check_date()
        assert window._results.document().firstBlock().text() == "Tue, 2027-03-02"

        current[0] = date(2027, 3, 3)
        window._date_refresh._on_application_state(Qt.ApplicationState.ApplicationActive)
        assert window._results.document().firstBlock().text() == "Wed, 2027-03-03"

        window._input.setPlainText("today")
        window._run_command("/paste-last-result")
        assert window._input.toPlainText().startswith("@2027-03-03")
        assert window._date_refresh._last_evaluated == current[0]
    finally:
        window._save_timer.stop()
        window.close()


def test_main_window_accepts_currency_network_collaborator(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, _, _ = main_window
    network = MagicMock()
    window = MainWindow(currency_network=network)
    try:
        assert window._currency._network is network
    finally:
        window._save_timer.stop()
        window.close()


@pytest.mark.parametrize("alias", ["/about", "/info"])
def test_about_aliases_open_about_window(
    main_window: tuple[QApplication, MainWindow, QSettings],
    monkeypatch: pytest.MonkeyPatch,
    alias: str,
) -> None:
    _, window, _ = main_window
    about = MagicMock()
    monkeypatch.setattr(gui.main_window, "create_about_window", lambda: about)
    window._run_command(alias)
    assert window._about is about
    about.show.assert_called_once()


def test_syntax_color_command_routes_category_and_trimmed_value(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, _ = main_window
    window._appearance.set_syntax_color = MagicMock()
    window._run_command("/window-number-color  #123456  ")
    window._appearance.set_syntax_color.assert_called_once_with("number", "#123456")


def test_preferences_receive_original_argument_boundaries(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, _ = main_window
    window._chrome.set_opacity = MagicMock()
    window._prefs.set_bars = MagicMock()
    window._run_command("/window-opacity  80 ")
    window._run_command("/window-bars on now")
    window._chrome.set_opacity.assert_called_once_with("80")
    window._prefs.set_bars.assert_called_once_with("on now")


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


def test_window_bars_default_on_and_saved_command_restores(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, settings = main_window

    assert window._results.bars_enabled
    _enter(window, app, "/window-bars off")
    assert not window._results.bars_enabled
    assert settings.value("window/bars_enabled", type=bool) is False
    _enter(window, app, "/window-bars nonsense")
    assert not window._results.bars_enabled
    assert settings.value("window/bars_enabled", type=bool) is False
    window._save_timer.stop()
    window.close()

    restored = MainWindow()
    try:
        assert not restored._results.bars_enabled
        _enter(restored, app, "/window-bars ON")
        assert restored._results.bars_enabled
        assert settings.value("window/bars_enabled", type=bool) is True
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
