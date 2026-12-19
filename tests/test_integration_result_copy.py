"""MainWindow rendering remains the source of click-copied values."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from gui.main_window import MainWindow


def test_copy_and_paste_commands_use_result_text(qapp, tmp_path) -> None:
    from PySide6.QtCore import QSettings

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    window = MainWindow()
    try:
        window._input.setPlainText("1.20 + 2.30")
        window._run_command("/copy")
        copied = qapp.clipboard().text()
        assert copied == "1.20 + 2.30 = 3.50"
        window._run_command("/paste-last-result")
        assert window._input.toPlainText() == "3.501.20 + 2.30"
    finally:
        window._save_timer.stop()
        window.close()


def test_main_window_click_copies_rendered_result(qapp, tmp_path) -> None:
    from PySide6.QtCore import QSettings

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    window = MainWindow()
    window._input.setPlainText("1.20 + 2.30\n4 + 5")
    qapp.processEvents()
    window.show()
    qapp.processEvents()
    block = window._results.document().firstBlock()
    rect = window._results.blockBoundingGeometry(block).translated(window._results.contentOffset())
    point = QPoint(20, int(rect.center().y()))
    QTest.mouseClick(
        window._results.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        point,
    )
    assert qapp.clipboard().text() == block.text() == "3.50"
    window.close()


@pytest.mark.parametrize("module", ["gui.document_styles", "gui.result_formatting"])
def test_formatting_modules_import_standalone(module: str) -> None:
    # A fresh interpreter is needed: other imports here would hide an import cycle.
    completed = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        cwd=Path(__file__).parents[1],
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert completed.returncode == 0, completed.stderr
