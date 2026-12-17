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
from gui.themes import THEMES, color_contrast, effective_result_bar_palette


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


def test_theme_applies_and_persists_result_bar_palette(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, settings = main_window

    window._appearance.set_theme("nord")

    assert window._results.bar_palette == effective_result_bar_palette(
        THEMES["nord"].background, THEMES["nord"].result_bars
    )
    assert settings.value("window/result_bar_fill") == THEMES["nord"].result_bars.fill
    assert settings.value("window/result_bar_warning") == THEMES["nord"].result_bars.warning
    expected = window._results.bar_palette
    window._save_timer.stop()
    window.close()

    restored = MainWindow()
    try:
        assert restored._results.bar_palette == expected
    finally:
        restored._save_timer.stop()
        restored.close()


def test_custom_background_recomputes_bar_palette_without_resetting_visibility(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, settings = main_window
    window._appearance.set_theme("dracula")
    original = window._results.bar_palette

    window._appearance.set_color("window/bg_color", "#fdf6e3")

    effective = window._results.bar_palette
    assert effective != original
    assert effective.track != "#fdf6e3"
    assert effective.border != "#fdf6e3"
    assert effective.fill != "#fdf6e3"
    assert effective.warning != "#fdf6e3"
    assert color_contrast(effective.track, "#fdf6e3") >= 3.0
    assert color_contrast(effective.border, "#fdf6e3") >= 3.0
    assert color_contrast(effective.fill, effective.track) >= 3.0
    assert color_contrast(effective.warning, effective.track) >= 3.0
    assert window._results.bars_enabled
    assert settings.value("window/bars_enabled", None) is None


def test_legacy_and_invalid_saved_bar_colors_fall_back_safely(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, settings = main_window
    settings.remove("window/result_bar_track")
    settings.setValue("window/result_bar_border", "not-a-color")
    window._save_timer.stop()
    window.close()

    restored = MainWindow()
    try:
        palette = restored._results.bar_palette
        assert palette is not None
        assert palette.track != ""
        assert palette.border != "not-a-color"
        assert restored._results.bars_enabled
    finally:
        restored._save_timer.stop()
        restored.close()


def test_gutter_sizing_tracks_eligibility_when_result_text_is_unchanged(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    app, window, _ = main_window
    window.resize(1000, 600)
    app.processEvents()
    window._input.setPlainText("12345")
    plain_width = window._results.width()
    window._input.setPlainText("5000 as % of 100")

    assert window._results.toPlainText().strip() == "5000%"
    assert window._results.width() > plain_width

    window._input.clear()

    assert not window._results.has_eligible_bar
    window._input.setPlainText("5000 as % of 100")
    window.show()
    app.processEvents()
    window.resize(320, 240)
    app.processEvents()
    assert window._results.gutter_width == 0


def test_percent_ratio_document_rows_have_bar_metadata_but_reuse_rows_do_not(
    main_window: tuple[QApplication, MainWindow, QSettings],
) -> None:
    _, window, _ = main_window
    window._input.setPlainText(
        "food = 400\n82.40 + 61.15 as % of food\n$prev\n"
        "40 as a % of 100\n100%\n"
    )

    rows = window._results.toPlainText().split("\n")

    assert rows[1].endswith("35.89%")
    assert window._results.row_has_bar(1)
    assert not window._results.row_has_bar(2)
    assert window._results.row_has_bar(3)
    assert not window._results.row_has_bar(4)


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
