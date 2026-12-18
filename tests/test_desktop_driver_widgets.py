from __future__ import annotations

from datetime import date

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from desktop_driver.widgets import read_main, read_state, submit_command, type_text
from gui.main_window import MainWindow


def test_readback_keeps_blank_and_trailing_rows_aligned(
    qapp: QApplication, tmp_path, monkeypatch
) -> None:
    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    settings.clear()
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    window = MainWindow(date_provider=lambda: date(2026, 12, 18))
    try:
        type_text(window, "2 + 3\n\nname = 4\n")
        snapshot = read_main(window)
        assert snapshot.input_text == "2 + 3\n\nname = 4\n"
        assert [row.number for row in snapshot.rows] == [1, 2, 3, 4]
        assert [row.input_text for row in snapshot.rows] == ["2 + 3", "", "name = 4", ""]
        assert len(snapshot.rows) == window._results.document().blockCount()
        first_block = window._results.document().findBlockByNumber(0)
        assert snapshot.rows[0].result_text == first_block.text()
        assert snapshot.rows[2].result.success
        assert snapshot.rows[2].result.assigned_name == "name"
    finally:
        window.close()
        qapp.processEvents()


def test_command_uses_editor_return_and_state_is_live(
    qapp: QApplication, tmp_path, monkeypatch
) -> None:
    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    settings.clear()
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    monkeypatch.setattr("gui.window_chrome.QSettings", lambda: settings)
    monkeypatch.setattr("desktop_driver.widgets.QSettings", lambda: settings)
    window = MainWindow(date_provider=lambda: date(2026, 12, 18))
    window.show()
    try:
        type_text(window, "2 + 3")
        submit_command(window, "/window-on-top on")
        snapshot = read_main(window)
        state = read_state(window, backend="offscreen", today=date(2026, 12, 18))
        assert snapshot.input_text == "2 + 3\n"
        assert state.ready and state.visible
        assert state.on_top and state.on_top_flag
        assert state.saved_on_top
        assert not state.currency_enabled
        assert state.effective_date == "2026-12-18"
        assert state.width > 0 and state.height > 0
    finally:
        window.close()
        qapp.processEvents()


def test_command_appends_without_replacing_calculations(
    qapp: QApplication, tmp_path, monkeypatch
) -> None:
    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    window = MainWindow()
    try:
        type_text(window, "10\n20")
        submit_command(window, "/window-bars off")
        assert window._input.toPlainText() == "10\n20\n"
        assert not window._results.bars_enabled
    finally:
        window.close()
        qapp.processEvents()


def test_key_chords_and_invalid_targets(qapp: QApplication, tmp_path, monkeypatch) -> None:
    from desktop_driver.protocol import ProtocolError
    from desktop_driver.widgets import send_key

    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    window = MainWindow()
    try:
        window.show()
        send_key(window, "input", "Ctrl+A")
        type_text(window, "abcdef")
        send_key(window, "input", "Home")
        send_key(window, "input", "Shift+Return")
        assert window._input.toPlainText() == "\nabcdef"
        for target, chord in (("unknown", "Return"), ("input", "Ctrl+Q")):
            try:
                send_key(window, target, chord)
            except ProtocolError:
                pass
            else:
                raise AssertionError("invalid key target/chord accepted")
    finally:
        window.close()
        qapp.processEvents()


def test_help_readback_scroll_and_click_bounds(qapp: QApplication, tmp_path, monkeypatch) -> None:
    from desktop_driver.protocol import ProtocolError
    from desktop_driver.widgets import click_widget, read_help, send_key

    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    window = MainWindow()
    try:
        try:
            read_help(window)
        except RuntimeError:
            pass
        else:
            raise AssertionError("missing help window accepted")
        submit_command(window, "/help")
        help_window = window._help
        assert help_window is not None
        help_window.show()
        text = read_help(window)
        assert "Dates" in text
        browser = help_window._browser
        send_key(window, "help", "PageDown")
        assert browser.verticalScrollBar().value() > 0
        click_widget(window, "help", browser.width() // 2, browser.height() // 2)
        for x, y in ((-1, 0), (browser.width(), 0)):
            try:
                click_widget(window, "help", x, y)
            except ProtocolError:
                pass
            else:
                raise AssertionError("out-of-bounds click accepted")
    finally:
        window.close()
        qapp.processEvents()


def test_screenshot_captures_visible_widget_and_rejects_missing_help(
    qapp, tmp_path, monkeypatch
) -> None:
    from desktop_driver.widgets import capture_widget

    settings = QSettings(str(tmp_path / "driver.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr("gui.main_window.QSettings", lambda: settings)
    window = MainWindow()
    window.show()
    try:
        target = tmp_path / "main.png"
        result = capture_widget(window, "main", str(target), backend="offscreen")
        assert target.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert result.width > 0 and result.height > 0 and result.backend == "offscreen"
        try:
            capture_widget(window, "help", str(tmp_path / "missing.png"), backend="offscreen")
        except RuntimeError:
            pass
        else:
            raise AssertionError("missing help target captured")
    finally:
        window.close()
        qapp.processEvents()
