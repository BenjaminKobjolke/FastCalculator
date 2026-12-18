"""Own isolated calculator child processes and their temporary profiles."""

from __future__ import annotations

import json
import os
import ctypes
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from desktop_driver.protocol import (
    COMMAND_TIMEOUT_SECONDS,
    SHUTDOWN_TIMEOUT_SECONDS,
    ProtocolError,
)

IDLE_TIMEOUT_SECONDS = 900
# Longer than the host's own forced exit, so that exit is still observed.
_EXIT_WAIT_SECONDS = SHUTDOWN_TIMEOUT_SECONDS + 2


@dataclass(frozen=True, slots=True)
class SessionHandle:
    """Paths owned by a launched calculator session."""

    metadata_path: Path
    profile_dir: Path


def _read_metadata(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ProtocolError("session is absent or invalid") from error
    if not isinstance(value, dict):
        raise ProtocolError("session metadata is invalid")
    return value


def launch_session(
    *, today: date | None = None, language: str = "en", offscreen: bool = False,
    timeout: float = 20,
) -> SessionHandle:
    """Start a child host with a fresh, private QSettings namespace."""
    root = Path(tempfile.mkdtemp(prefix="fastcalculator-ui-"))
    metadata = root / "session.json"
    token = secrets.token_urlsafe(32)
    # "--token=": a random token may start with "-", which argparse would read as an option.
    args = [sys.executable, "-m", "desktop_driver.host", "--metadata", str(metadata),
            f"--token={token}", "--language", language]
    if today is not None:
        args.extend(("--today", today.isoformat()))
    if offscreen:
        args.append("--offscreen")
    env = os.environ.copy()
    checkout = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = checkout + os.pathsep + env.get("PYTHONPATH", "")
    if offscreen:
        env["QT_QPA_PLATFORM"] = "offscreen"
    process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, env=env,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if metadata.exists():
                value = _read_metadata(metadata)
                value["token"] = token
                return SessionHandle(metadata, root)
            if process.poll() is not None:
                raise RuntimeError("calculator host exited during startup")
            time.sleep(0.05)
        raise TimeoutError("calculator host startup timed out")
    except BaseException:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
        shutil.rmtree(root, ignore_errors=True)
        raise


def session_request(metadata_path: Path, command: str, **values: Any) -> Any:
    """Send one authenticated bounded request to the session's loopback host."""
    metadata = _read_metadata(metadata_path)
    try:
        with socket.create_connection(("127.0.0.1", int(metadata["port"])),
                                      timeout=COMMAND_TIMEOUT_SECONDS) as connection:
            message = json.dumps({"token": metadata["token"], "command": command, **values})
            connection.sendall(message.encode("utf-8") + b"\n")
            response = bytearray()
            while len(response) <= 1_048_576:
                chunk = connection.recv(65536)
                if not chunk:
                    break
                response.extend(chunk)
                if b"\n" in chunk:
                    break
    except (OSError, KeyError, ValueError) as error:
        raise ProtocolError("session is not available") from error
    try:
        result = json.loads(bytes(response).split(b"\n", 1)[0])
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ProtocolError("session returned an invalid response") from error
    return result


def _wait_for_exit(pid: int) -> bool:
    """Wait for a process to end; this only observes it and never signals it."""
    if os.name == "nt":
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if not handle:
            return True
        try:
            return bool(kernel.WaitForSingleObject(handle, _EXIT_WAIT_SECONDS * 1000) == 0)
        finally:
            kernel.CloseHandle(handle)
    deadline = time.monotonic() + _EXIT_WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(0.05)
    return False


def close_session(metadata_path: Path) -> None:
    """Ask the session's host to exit, then remove its profile once it is gone."""
    try:
        metadata = _read_metadata(metadata_path)
    except ProtocolError:
        return
    host_gone = False
    try:
        session_request(metadata_path, "close")
    except ProtocolError as error:
        # The host listens for its whole life, so a refused connection means it has ended.
        host_gone = isinstance(error.__cause__, ConnectionRefusedError)
    pid = metadata.get("pid")
    # The PID may be reused by now: never signal it. A hung host ends itself (see host.py).
    if not host_gone and not (isinstance(pid, int) and _wait_for_exit(pid)):
        raise ProtocolError("session did not close; its files were left in place")
    shutil.rmtree(metadata_path.parent, ignore_errors=True)
