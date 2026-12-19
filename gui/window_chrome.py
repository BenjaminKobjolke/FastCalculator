"""Persisted preferences for the calculator's title bar, opacity and z-order."""

from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QInputDialog

from app_logger import AppLogger
from gui.commands import WINDOW_ON_TOP_COMMAND
from gui.frameless_win import FramelessWindow
from gui.window_limits import MAX_OPACITY, MIN_OPACITY, clamp_opacity

_log = AppLogger.get(__name__)


class WindowChrome:
    """Own the window chrome settings and apply their command behavior."""

    def __init__(self, window: FramelessWindow, settings: QSettings | None = None) -> None:
        self._window = window
        self._settings = settings if settings is not None else QSettings()

    def restore(self) -> None:
        """Apply saved chrome preferences before the first window display."""
        frameless = bool(self._settings.value("window/frameless", False, type=bool))
        self._window.set_frameless(frameless, reshow=False)
        on_top = bool(self._settings.value("window/on_top", False, type=bool))
        self._window.set_stays_on_top(on_top, reshow=False)
        saved_opacity = self._settings.value("window/opacity")
        if saved_opacity is not None:
            self._window.setWindowOpacity(clamp_opacity(int(saved_opacity)) / 100)

    def set_opacity(self, arg: str) -> None:
        """Set opacity from a command argument or ask for a value."""
        if not arg:
            current = round(self._window.windowOpacity() * 100)
            value, ok = QInputDialog.getInt(
                self._window, "Window opacity", "Opacity %:", current, MIN_OPACITY, MAX_OPACITY
            )
            if not ok:
                return
            arg = str(value)
        if not arg.isdigit():
            _log.info("ignored /window-opacity with non-numeric arg %r", arg)
            return
        percent = clamp_opacity(int(arg))
        self._window.setWindowOpacity(percent / 100)
        self._settings.setValue("window/opacity", percent)

    def toggle_title(self) -> None:
        """Toggle and persist the title bar state."""
        frameless = not self._window.is_frameless
        self._window.set_frameless(frameless)
        self._settings.setValue("window/frameless", frameless)

    def set_on_top(self, arg: str) -> None:
        """Toggle z-order or set it explicitly with ``on`` or ``off``."""
        normalized = arg.strip().lower()
        if normalized == "":
            enabled = not self._window.is_on_top
        elif normalized in ("on", "off"):
            enabled = normalized == "on"
        else:
            _log.info("ignored %s with invalid arg %r", WINDOW_ON_TOP_COMMAND, arg)
            return

        if enabled != self._window.is_on_top:
            self._window.set_stays_on_top(enabled)
        self._settings.setValue("window/on_top", enabled)
