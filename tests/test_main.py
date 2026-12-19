"""Startup without the optional automated-screenshot-connector package."""

from __future__ import annotations

import importlib
import logging
import sys
from types import ModuleType
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow

CONNECTOR = "automated_screenshot_connector"


@pytest.fixture
def main_without_connector(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    # None in sys.modules makes Python raise ModuleNotFoundError on import.
    monkeypatch.setitem(sys.modules, CONNECTOR, None)
    for name in ("main", "demo.playback", "demo.scripts"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    return importlib.import_module("main")


def test_plain_start_works_without_connector(
    qapp: QApplication,  # QIcon crashes the process when no Qt app exists
    main_without_connector: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_class = MagicMock(spec=QApplication)
    app_class.return_value.exec.return_value = 7
    window_class = MagicMock(spec=MainWindow)
    monkeypatch.setattr("PySide6.QtWidgets.QApplication", app_class)
    monkeypatch.setattr("gui.main_window.MainWindow", window_class)
    monkeypatch.setattr("gui.i18n.set_language", lambda _language: None)
    monkeypatch.setattr(sys, "argv", ["main.py"])

    assert main_without_connector.main() == 7
    window_class.return_value.show.assert_called_once_with()


def test_demo_start_reports_missing_connector(
    main_without_connector: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(sys, "argv", ["main.py", "--automation-demo", "1"])

    with caplog.at_level(logging.ERROR):
        assert main_without_connector.main() == 2
    assert "automated-screenshot-connector" in caplog.text
