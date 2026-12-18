"""Numi-style notepad window: type on the left, live results on the right."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QCloseEvent, QFont, QFontMetrics, QGuiApplication, QResizeEvent
from PySide6.QtNetwork import QNetworkAccessManager
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QWidget

from app_logger import AppLogger
from gui.command_edit import CommandEdit
from gui.commands import (
    PASTE_LAST_RESULT_COMMAND,
    WINDOW_BARS_COMMAND,
    WINDOW_ON_TOP_COMMAND,
    result_command_text,
)
from gui.currency_prefs import CurrencyPrefs
from gui.currency_rates import currency_hint
from gui.date_refresh import DateRefresh
from gui.document_evaluator import evaluate_document, pane_texts
from gui.font_scale import MIN_RESULT_CHARS, clamp_font_size, results_width
from gui.font_shortcuts import install_font_shortcuts
from gui.frameless_win import FramelessWindow
from gui.help_window import (
    MarkdownWindow,
    create_about_window,
    create_help_window,
    create_release_notes_window,
)
from gui.highlighter import MathHighlighter
from gui.i18n import t
from gui.i18n_keys import TK
from gui.results_pane import ResultsPane
from gui.syntax import CATEGORIES
from gui.window_appearance import Appearance
from gui.window_chrome import WindowChrome
from gui.window_prefs import EditorPrefs

_log = AppLogger.get(__name__)


class MainWindow(FramelessWindow):
    def __init__(
        self,
        *,
        date_provider: Callable[[], date] = date.today,
        currency_network: QNetworkAccessManager | None = None,
    ) -> None:
        super().__init__()
        self._date_provider = date_provider
        self.setWindowTitle("FastCalculator")
        self.resize(640, 420)
        self._chrome = WindowChrome(self, QSettings())
        self._chrome.restore()

        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        saved_size = QSettings().value("editor/font_point_size")
        font.setPointSize(clamp_font_size(int(saved_size)) if saved_size is not None else 12)
        self._font = font

        self._help: MarkdownWindow | None = None
        self._notes: MarkdownWindow | None = None
        self._about: MarkdownWindow | None = None

        self._input = CommandEdit()
        self._input.setFont(font)
        self._input.setFrameStyle(0)
        # No wrapping: a wrapped input row has no matching row in the results pane.
        self._input.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._input.command_entered.connect(self._run_command)

        saved_text = str(QSettings().value("document/text", "", type=str))
        if saved_text:
            self._input.setPlainText(saved_text)
            pos = int(str(QSettings().value("document/cursor", 0)))
            cursor = self._input.textCursor()
            cursor.setPosition(min(pos, len(saved_text)))
            self._input.setTextCursor(cursor)

        self._results = ResultsPane()
        self._results.setFont(font)
        self._results.barLayoutChanged.connect(self._update_results_width)
        self._result_chars = 0

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._input, 1)
        layout.addWidget(self._results, 0)
        self.setCentralWidget(container)

        self._highlighter = MathHighlighter(self._input.document())
        self._appearance = Appearance(self, self._highlighter, self._results)
        self._appearance.restore_colors()
        self._prefs = EditorPrefs(
            self,
            (self._input.document(), self._results.document()),
            self._results,
            self._update_results_width,
            self._recalculate,
        )
        self._prefs.restore_margin()
        self._prefs.restore_round()
        self._prefs.restore_bars()
        self._currency = CurrencyPrefs(self._recalculate, network=currency_network)
        self._currency.restore()
        self._date_refresh = DateRefresh(self, self._date_provider, self._refresh_for_date)
        self._date_refresh.start()
        self._update_results_width()

        self._input.textChanged.connect(self._recalculate)

        # ponytail: debounced autosave — one single-shot timer, .start() on each
        # keystroke restarts it, so we only write ~800ms after typing stops.
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self._save_document)
        self._input.textChanged.connect(self._save_timer.start)

        self._recalculate()  # populate results for restored text
        install_font_shortcuts(self, self._adjust_font)
        self._sync_scrollbars()
        self._restore_geometry()

    def _adjust_font(self, delta: int) -> None:
        size = clamp_font_size(self._font.pointSize() + delta)
        if size == self._font.pointSize():
            return
        self._font.setPointSize(size)
        self._input.setFont(self._font)
        self._results.setFont(self._font)
        self._update_results_width()
        QSettings().setValue("editor/font_point_size", size)

    def _update_results_width(self) -> None:
        if not hasattr(self, "_results"):
            return
        char_w = QFontMetrics(self._font).horizontalAdvance("0")
        margin = round(self._results.document().documentMargin())
        max_pane_width = max(1, self.width() // 2)
        min_text_width = char_w * MIN_RESULT_CHARS + 2 * margin
        self._results.set_gutter_limit(max(0, max_pane_width - min_text_width))
        desired = results_width(
            char_w,
            margin,
            self._result_chars,
            gutter_px=self._results.gutter_width,
        )
        self._results.setFixedWidth(min(desired, max_pane_width))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_results_width()

    def _recalculate(self) -> None:
        self._refresh_for_date(self._date_provider())

    def _refresh_for_date(self, today: date) -> None:
        lines = self._input.toPlainText().split("\n")
        results = evaluate_document("\n".join(lines), self._currency.rates, today=today)
        self._date_refresh.record_evaluated(today)
        result_lines = pane_texts(
            lines,
            results,
            currency_hint=currency_hint(self._currency.enabled),
            total_hint=t(TK.RESULTS_GRAND_TOTAL_UNIT_CONFLICT_HINT),
            category_hint=t(TK.RESULTS_CATEGORY_UNIT_CONFLICT_HINT),
            max_decimals=self._prefs.round_decimals,
        )
        self._results.update_rows(result_lines, results)
        widest = max((len(s) for s in result_lines), default=0)
        if widest != self._result_chars:
            self._result_chars = widest
            self._update_results_width()

    def _run_command(self, name: str) -> None:
        _log.info("ran %s", name)
        if name == "/clear":
            self._input.clear()
            return
        if name == "/exit":
            self.close()
            return
        if name == "/help":
            self._help = self._show_markdown(self._help, create_help_window)
            return
        if name == "/release-notes":
            self._notes = self._show_markdown(self._notes, create_release_notes_window)
            return
        if name in ("/about", "/info"):
            self._about = self._show_markdown(self._about, create_about_window)
            return
        if name.startswith("/window-opacity"):
            self._chrome.set_opacity(name.partition(" ")[2].strip())
            return
        if name == WINDOW_ON_TOP_COMMAND or name.startswith(f"{WINDOW_ON_TOP_COMMAND} "):
            self._chrome.set_on_top(name.partition(" ")[2])
            return
        if name == "/window-title":
            self._chrome.toggle_title()
            return
        if name.startswith("/window-background-color"):
            self._appearance.set_color("window/bg_color", name.partition(" ")[2].strip())
            return
        if name.startswith("/window-font-color"):
            self._appearance.set_color("window/font_color", name.partition(" ")[2].strip())
            return
        if name.startswith("/window-theme"):
            self._appearance.set_theme(name.partition(" ")[2].strip())
            return
        if name == WINDOW_BARS_COMMAND or name.startswith(f"{WINDOW_BARS_COMMAND} "):
            self._prefs.set_bars(name.partition(" ")[2])
            return
        if name.startswith("/window-margin"):
            self._prefs.set_margin(name.partition(" ")[2].strip())
            return
        if name.startswith("/round"):
            self._prefs.set_round(name.partition(" ")[2].strip())
            return
        if name.startswith("/currency-rates"):
            self._currency.set_download(name.partition(" ")[2].strip())
            return
        if name.startswith("/window-highlighting"):
            self._appearance.set_highlighting(name.partition(" ")[2].strip())
            return
        for category in CATEGORIES:
            if name.startswith(f"/window-{category}-color"):
                self._appearance.set_syntax_color(category, name.partition(" ")[2].strip())
                return
        # The command line was already removed by the widget, so the document
        # holds only real lines to copy.
        lines = self._input.toPlainText().split("\n")
        today = self._date_provider()
        results = evaluate_document("\n".join(lines), self._currency.rates, today=today)
        self._date_refresh.record_evaluated(today)
        text = result_command_text(name, lines, results, self._prefs.round_decimals)
        if name == PASTE_LAST_RESULT_COMMAND:
            self._input.textCursor().insertText(text)
        else:
            QGuiApplication.clipboard().setText(text)

    def _show_markdown(
        self, window: MarkdownWindow | None, factory: Callable[[], MarkdownWindow]
    ) -> MarkdownWindow:
        # Non-modal, single instance: reopening raises the existing window.
        if window is None:
            window = factory()
        window.show()
        window.raise_()
        window.activateWindow()
        return window

    def _sync_scrollbars(self) -> None:
        # keep both panes aligned row-for-row while scrolling
        src = self._input.verticalScrollBar()
        dst = self._results.verticalScrollBar()
        src.valueChanged.connect(dst.setValue)

    def _restore_geometry(self) -> None:
        saved = QSettings().value("window/geometry")
        if saved is not None:
            self.restoreGeometry(saved)
        self._ensure_on_screen()

    def _ensure_on_screen(self) -> None:
        # A saved position can land off every screen (monitor unplugged, resized).
        # If the window center isn't on any available screen, center on primary.
        center = self.frameGeometry().center()
        if any(s.availableGeometry().contains(center) for s in QGuiApplication.screens()):
            return
        primary = QGuiApplication.primaryScreen()
        if primary is not None:
            frame = self.frameGeometry()
            frame.moveCenter(primary.availableGeometry().center())
            self.move(frame.topLeft())

    def _save_document(self) -> None:
        QSettings().setValue("document/text", self._input.toPlainText())
        QSettings().setValue("document/cursor", self._input.textCursor().position())

    def closeEvent(self, event: QCloseEvent) -> None:
        self._date_refresh.stop()
        QSettings().setValue("window/geometry", self.saveGeometry())
        self._save_document()
        # Parentless top-level windows must close too, so the app can quit.
        for extra in (self._help, self._notes, self._about):
            if extra is not None:
                extra.close()
        super().closeEvent(event)
