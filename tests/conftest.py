"""Shared, isolated Qt fixtures for GUI interaction tests."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

import gui.currency_prefs
import gui.main_window
import gui.window_appearance
import gui.window_prefs
from gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    # Qt picks its platform plugin when QApplication is constructed.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    return app


@pytest.fixture
def main_window(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[QApplication, MainWindow, QSettings]]:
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
        yield qapp, window, settings
    finally:
        window._save_timer.stop()
        window.close()
        qapp.processEvents()
