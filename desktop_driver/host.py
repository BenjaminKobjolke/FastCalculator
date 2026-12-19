"""Qt child process for one isolated desktop-driver session."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
import socketserver
import sys
import threading
import time
from datetime import date
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QCoreApplication, QIODevice, QSettings, QTimer, Qt, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply
from PySide6.QtWidgets import QApplication

from app_logger import AppLogger
from gui.main_window import MainWindow
from desktop_driver.protocol import SHUTDOWN_TIMEOUT_SECONDS
from desktop_driver.widgets import (
    capture_widget,
    click_widget,
    read_help,
    read_main,
    read_state,
    send_key,
    submit_command,
    type_text,
)

_LOGGER = AppLogger.get(__name__)


class _OfflineReply(QNetworkReply):
    """Complete currency requests locally so the driver cannot reach the network."""

    def __init__(self, request: Any, operation: Any, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.setRequest(request)
        self.setUrl(request.url())
        self.setOperation(operation)
        self.open(QIODevice.OpenModeFlag.ReadOnly | QIODevice.OpenModeFlag.Unbuffered)
        self.setError(
            QNetworkReply.NetworkError.ContentAccessDenied, "network disabled in UI driver"
        )
        QTimer.singleShot(0, self._finish)

    def abort(self) -> None:
        self._finish()

    def bytesAvailable(self) -> int:
        return 0

    def readData(self, maximum: int) -> bytes:
        del maximum
        return b""

    def _finish(self) -> None:
        self.finished.emit()


class _OfflineNetwork(QNetworkAccessManager):
    def createRequest(
        self, operation: Any, request: Any, outgoing_data: Any = None
    ) -> QNetworkReply:
        del outgoing_data
        return _OfflineReply(request, operation, self)


class _Dispatch(QObject):
    """Move socket requests onto the Qt thread before touching widgets."""

    requested = Signal(dict, object)
    stop_requested = Signal()

    def __init__(self, window: MainWindow, *, backend: str, today: date) -> None:
        super().__init__()
        self._window = window
        self._backend = backend
        self._today = today
        self.requested.connect(self.handle, Qt.ConnectionType.QueuedConnection)

    def handle(self, request: dict[str, Any], reply: Any) -> None:
        if request.get("command") == "close":
            reply({"ok": True})
            self.stop_requested.emit()
            return
        try:
            command = request.get("command")
            if self._dispatch_action(command, request, reply):
                return
            self._reply_snapshot(command, request, reply)
        except (RuntimeError, ValueError, TypeError) as error:
            reply({"ok": False, "error": str(error)})

    def _dispatch_action(self, command: Any, request: dict[str, Any], reply: Any) -> bool:
        if command in {"read", "state"}:
            return False
        if command == "screenshot":
            capture = capture_widget(self._window, request.get("target"), request.get("path"),
                                     backend=self._backend)
            reply({"ok": True, "screenshot": asdict(capture)})
            return True
        if command == "reset":
            self._reset_window()
            return False
        self._dispatch_widget_action(command, request)
        return False

    def _dispatch_widget_action(self, command: Any, request: dict[str, Any]) -> None:
        if command == "type":
            text = request.get("text")
            if not isinstance(text, str):
                raise ValueError("text is required")
            type_text(self._window, text)
        elif command == "command":
            text = request.get("text")
            if not isinstance(text, str) or not text.startswith("/"):
                raise ValueError("slash command text is required")
            submit_command(self._window, text)
        elif command == "key":
            send_key(self._window, request.get("target"), request.get("chord"))
        elif command == "click":
            click_widget(self._window, request.get("target"), request.get("x"), request.get("y"))
        else:
            raise ValueError("command is not available in this checkpoint")

    def _reset_window(self) -> None:
        self._window.close()
        self._window._save_timer.stop()
        settings = QSettings()
        settings.clear()
        settings.setValue("currency/download", False)
        settings.sync()
        self._window = MainWindow(date_provider=lambda: self._today,
                                  currency_network=_OfflineNetwork())
        self._window.show()

    def _reply_snapshot(self, command: Any, request: dict[str, Any], reply: Any) -> None:
        if command == "read" and request.get("target", "main") == "help":
            reply({"ok": True, "text": read_help(self._window)})
            return
        result = read_main(self._window)
        state = read_state(self._window, backend=self._backend, today=self._today)
        reply({"ok": True, "snapshot": asdict(result), "state": asdict(state)})


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        line = self.rfile.readline(1_048_577)
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.pop("token", None) != self.server.token:
                response = {"ok": False, "error": "authentication failed"}
            else:
                if request.get("command") == "close":
                    # A hung Qt thread cannot quit itself, and callers never kill by PID.
                    force_exit = threading.Timer(SHUTDOWN_TIMEOUT_SECONDS, os._exit, args=(1,))
                    force_exit.daemon = True
                    force_exit.start()
                event = threading.Event()
                box: list[dict[str, Any]] = []

                def reply(value: dict[str, Any]) -> None:
                    box.append(value)
                    event.set()

                self.server.dispatch.requested.emit(request, reply)
                self.server.last_activity = time.monotonic()
                if event.wait(10):
                    response = box[0]
                else:
                    response = {"ok": False, "error": "command timed out"}
        except (json.JSONDecodeError, UnicodeError, ValueError):
            response = {"ok": False, "error": "invalid request"}
        self.wfile.write(json.dumps(response, separators=(",", ":"), default=str).encode() + b"\n")


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--token", required=True)
    parser.add_argument("--language", choices=("en", "de"), default="en")
    parser.add_argument("--today")
    parser.add_argument("--offscreen", action="store_true")
    return parser.parse_args()


def _write_metadata(path: Path, data: dict[str, Any]) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(temp, path)


def main() -> int:
    args = _arguments()
    app = QApplication(sys.argv[:1])
    QCoreApplication.setOrganizationName("FastCalculatorDriver")
    QCoreApplication.setApplicationName("Session")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                      str(args.metadata.parent))
    settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                         "FastCalculatorDriver", "Session")
    settings.setFallbacksEnabled(False)
    QSettings().setFallbacksEnabled(False)
    settings.setValue("currency/download", False)
    settings.sync()
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler)
    server.daemon_threads = True
    server.token = args.token
    server.last_activity = time.monotonic()
    today = date.fromisoformat(args.today) if args.today else date.today()
    window = MainWindow(date_provider=lambda: today, currency_network=_OfflineNetwork())
    window.show()
    backend = "offscreen" if args.offscreen else "native"
    dispatch = _Dispatch(window, backend=backend, today=today)
    server.dispatch = dispatch
    dispatch.stop_requested.connect(app.quit)
    expiry = QTimer()
    expiry.setInterval(1000)
    expiry.timeout.connect(
        lambda: app.quit()
        if time.monotonic() - server.last_activity >= 900
        or (os.environ.get("TICKETS_RUN_DEADLINE_EPOCH")
            and time.time() >= int(os.environ["TICKETS_RUN_DEADLINE_EPOCH"]))
        else None
    )
    expiry.start()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _write_metadata(args.metadata, {"port": server.server_address[1], "token": args.token,
                                   "pid": os.getpid(), "profile_dir": str(args.metadata.parent),
                                   "language": args.language, "today": today.isoformat(),
                                   "backend": os.environ.get("QT_QPA_PLATFORM", "native"),
                                   "started": time.time()})
    result = app.exec()
    dispatch._window._save_timer.stop()
    dispatch._window.close()
    server.shutdown()
    server.server_close()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
