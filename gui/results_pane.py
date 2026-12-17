"""Results view that copies the value represented by a clicked row."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent, QTextBlock, QTextOption
from PySide6.QtWidgets import QPlainTextEdit, QToolTip

from engine import EvalResult
from gui.i18n import t
from gui.i18n_keys import TK

COPIED_HINT_MILLISECONDS = 800
_DRAG_DISTANCE = 5


class ResultsPane(QPlainTextEdit):
    """Display rendered rows and copy only successful, valued results."""

    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setFrameStyle(0)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.document().setDefaultTextOption(QTextOption(Qt.AlignmentFlag.AlignRight))
        self._results: list[EvalResult] = []
        self._press_pos: QPoint | None = None
        self._press_block = -1

    def update_rows(self, rows: Sequence[str], results: Sequence[EvalResult]) -> None:
        """Replace visible text and the aligned eligibility metadata together."""
        if len(rows) != len(results):
            raise ValueError("Rows and evaluation results must align")
        QToolTip.hideText()
        self.setPlainText("\n".join(rows))
        self._results = list(results)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        is_left = event.button() == Qt.MouseButton.LeftButton
        self._press_pos = pos if is_left else None
        self._press_block = self._block_at(pos) if is_left else -1
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        copy_block = -1
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._press_pos is not None
            and (pos - self._press_pos).manhattanLength() <= _DRAG_DISTANCE
        ):
            block_number = self._block_at(pos)
            if block_number == self._press_block:
                copy_block = block_number
        self._press_pos = None
        self._press_block = -1
        super().mouseReleaseEvent(event)
        if copy_block >= 0:
            self._copy_block(copy_block, event.globalPosition().toPoint())

    def _block_at(self, pos: QPoint) -> int:
        cursor = self.cursorForPosition(pos)
        block: QTextBlock = cursor.block()
        if not block.isValid():
            return -1
        rect = self.blockBoundingGeometry(block).translated(self.contentOffset())
        return block.blockNumber() if rect.top() <= pos.y() <= rect.bottom() else -1

    def _copy_block(self, block_number: int, global_pos: QPoint) -> None:
        if block_number < 0 or block_number >= len(self._results):
            return
        result = self._results[block_number]
        text = self.document().findBlockByNumber(block_number).text()
        if not result.success or result.value is None or not text:
            return
        QGuiApplication.clipboard().setText(text)
        QToolTip.showText(
            global_pos, t(TK.RESULTS_COPIED), self, self.rect(), COPIED_HINT_MILLISECONDS
        )
