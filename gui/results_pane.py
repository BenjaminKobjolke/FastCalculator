"""Results view that copies the value represented by a clicked row."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
    QTextBlock,
    QTextOption,
)
from PySide6.QtWidgets import QPlainTextEdit, QToolTip, QWidget

from engine import EvalResult
from gui.i18n import t
from gui.i18n_keys import TK
from gui.result_bars import (
    BAR_EDGE_PADDING_PX,
    BAR_HEIGHT_EM,
    BAR_MIN_HEIGHT_PX,
    bar_state,
    preferred_gutter_width,
)
from gui.themes import ResultBarPalette

COPIED_HINT_MILLISECONDS = 800
_DRAG_DISTANCE = 5


class _ResultBarGutter(QWidget):
    """Paint percentage bars outside the result document and route bar clicks."""

    def __init__(self, pane: ResultsPane) -> None:
        super().__init__(pane)
        self._pane = pane
        self._press_pos: QPoint | None = None
        self._press_block = -1
        self.hide()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        palette = self._pane.bar_palette
        if palette is None or not self._pane.bars_enabled:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(QPen(QColor(palette.border), 1))
        painter.setBrush(QColor(palette.track))
        for number, result in enumerate(self._pane.results):
            state = bar_state(result)
            if state is None:
                continue
            block = self._pane.document().findBlockByNumber(number)
            if not block.isValid():
                continue
            rect = self._bar_rect(number)
            if rect.isEmpty() or not rect.intersects(self.rect()):
                continue
            painter.drawRect(rect)
            if state.fraction > 0:
                # drawRect's outline ends one pixel past rect's right and bottom edges.
                fill = rect.adjusted(1, 1, 0, 0)
                fill.setWidth(round(fill.width() * state.fraction))
                painter.fillRect(
                    fill,
                    QColor(palette.warning if state.warning else palette.fill),
                )

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        self._pane._position_gutter()
        super().resizeEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        self._press_pos = pos if event.button() == Qt.MouseButton.LeftButton else None
        self._press_block = self._block_at(pos) if self._press_pos is not None else -1
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        block = self._block_at(pos)
        should_copy = (
            event.button() == Qt.MouseButton.LeftButton
            and self._press_pos is not None
            and (pos - self._press_pos).manhattanLength() <= _DRAG_DISTANCE
            and block >= 0
            and block == self._press_block
            and self._bar_rect(block).contains(pos)
        )
        self._press_pos = None
        self._press_block = -1
        if should_copy:
            self._pane._copy_block(block, event.globalPosition().toPoint())
        super().mouseReleaseEvent(event)

    def _block_at(self, pos: QPoint) -> int:
        pane_pos = self.mapTo(self._pane, pos)
        viewport_pos = self._pane.viewport().mapFrom(self._pane, pane_pos)
        return self._pane._block_at(viewport_pos)

    def _bar_rect(self, block_number: int) -> QRect:
        block = self._pane.document().findBlockByNumber(block_number)
        if not block.isValid():
            return QRect()
        row = self._pane.blockBoundingGeometry(block).translated(self._pane.contentOffset())
        center_y = int(row.center().y())
        height = max(
            BAR_MIN_HEIGHT_PX,
            round(self._pane.fontMetrics().height() * BAR_HEIGHT_EM),
        )
        left = BAR_EDGE_PADDING_PX
        width = max(0, self.width() - 2 * BAR_EDGE_PADDING_PX)
        return QRect(left, center_y - height // 2, width, height)


class ResultsPane(QPlainTextEdit):
    """Display rendered rows and copy only successful, valued results."""

    barLayoutChanged = Signal()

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
        self._bars_enabled = True
        self._bar_palette: ResultBarPalette | None = None
        self._gutter_width = 0
        self._gutter = _ResultBarGutter(self)
        self.updateRequest.connect(self._update_gutter)
        self.verticalScrollBar().valueChanged.connect(lambda _: self._gutter.update())

    @property
    def results(self) -> list[EvalResult]:
        """Current per-row evaluation metadata."""
        return self._results

    @property
    def bars_enabled(self) -> bool:
        return self._bars_enabled

    @property
    def bar_palette(self) -> ResultBarPalette | None:
        return self._bar_palette

    @property
    def gutter_width(self) -> int:
        return self._gutter_width

    @property
    def has_eligible_bar(self) -> bool:
        return self._bars_enabled and any(bar_state(result) for result in self._results)

    def row_has_bar(self, row: int) -> bool:
        return 0 <= row < len(self._results) and bar_state(self._results[row]) is not None

    def set_bars_enabled(self, enabled: bool) -> None:
        if self._bars_enabled == enabled:
            return
        self._bars_enabled = enabled
        self._update_gutter_width()

    def set_bar_palette(self, palette: ResultBarPalette) -> None:
        if self._bar_palette == palette:
            return
        self._bar_palette = palette
        self._gutter.update()

    def set_gutter_limit(self, available_px: int) -> None:
        desired = self._preferred_gutter_width()
        width = min(desired, max(0, available_px)) if self.has_eligible_bar else 0
        if width < desired:
            width = 0
        self._set_gutter_width(width)

    def update_rows(self, rows: Sequence[str], results: Sequence[EvalResult]) -> None:
        """Replace visible text and the aligned eligibility metadata together."""
        if len(rows) != len(results):
            raise ValueError("Rows and evaluation results must align")
        QToolTip.hideText()
        had_bars = self.has_eligible_bar
        self.setPlainText("\n".join(rows))
        self._results = list(results)
        self._update_gutter_width(had_bars)
        self._gutter.update()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._position_gutter()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == event.Type.FontChange:
            self._update_gutter_width()
            self._gutter.update()

    def _preferred_gutter_width(self) -> int:
        char_width = self.fontMetrics().horizontalAdvance("0")
        return preferred_gutter_width(char_width)

    def _update_gutter_width(self, was_eligible: bool | None = None) -> None:
        eligible = self.has_eligible_bar
        width = self._preferred_gutter_width() if eligible else 0
        self._set_gutter_width(width)
        if was_eligible is not None and was_eligible != eligible:
            self.barLayoutChanged.emit()

    def _set_gutter_width(self, width: int) -> None:
        if width == self._gutter_width:
            return
        self._gutter_width = width
        self.setViewportMargins(0, 0, width, 0)
        self._position_gutter()
        self._gutter.setVisible(width > 0)
        self._gutter.update()
        self.barLayoutChanged.emit()

    def _position_gutter(self) -> None:
        if not hasattr(self, "_gutter"):
            return
        viewport = self.viewport().geometry()
        self._gutter.setGeometry(
            viewport.right() + 1,
            viewport.top(),
            self._gutter_width,
            viewport.height(),
        )

    def _update_gutter(self, rect: QRect, dy: int) -> None:
        del rect, dy
        self._gutter.update()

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
