"""Refresh the document when its local calendar date changes."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtCore import QCoreApplication, QObject, QTimer, Qt


class DateRefresh(QObject):
    """Own the date polling timer and application activation connection."""

    def __init__(
        self,
        parent: QObject,
        date_provider: Callable[[], date],
        refresh: Callable[[date], None],
    ) -> None:
        super().__init__(parent)
        self._date_provider = date_provider
        self._refresh = refresh
        self._last_evaluated: date | None = None
        self.stopped = False
        self.timer = QTimer(self)
        self.timer.setInterval(30_000)
        self.timer.timeout.connect(self.check_date)
        application = QCoreApplication.instance()
        self._application = application
        if application is not None:
            application.applicationStateChanged.connect(self._on_application_state)

    def start(self) -> None:
        self.timer.start()

    def record_evaluated(self, today: date) -> None:
        self._last_evaluated = today

    def check_date(self) -> None:
        if self.stopped:
            return
        today = self._date_provider()
        if self._last_evaluated != today:
            self._last_evaluated = today
            self._refresh(today)

    def _on_application_state(self, state: Qt.ApplicationState) -> None:
        if state == Qt.ApplicationState.ApplicationActive:
            self.check_date()

    def stop(self) -> None:
        if self.stopped:
            return
        self.stopped = True
        self.timer.stop()
        if self._application is not None:
            self._application.applicationStateChanged.disconnect(self._on_application_state)

