"""Click behavior for the results pane."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from engine import EvalResult
from gui.results_pane import ResultsPane


def test_click_copies_successful_row_and_ignores_blank(qapp) -> None:
    pane = ResultsPane()
    pane.resize(240, 100)
    pane.update_rows(["42", ""], [EvalResult.ok(42), EvalResult.fail("empty")])
    pane.show()
    qapp.processEvents()
    clipboard = qapp.clipboard()

    row = pane.blockBoundingGeometry(pane.document().firstBlock()).translated(pane.contentOffset())
    point = QPoint(20, int(row.center().y()))
    QTest.mouseClick(
        pane.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        point,
    )
    qapp.processEvents()
    assert clipboard.text() == "42"

    pane.close()
