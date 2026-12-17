"""MainWindow integration tests for percentage-result bars."""

from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow
from gui.themes import THEMES, color_contrast, effective_result_bar_palette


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
