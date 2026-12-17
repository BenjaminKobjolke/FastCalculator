"""MainWindow rendering remains the source of click-copied values."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from gui.main_window import MainWindow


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
