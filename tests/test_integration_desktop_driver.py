from __future__ import annotations

import json
import os
import socket
import socketserver
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from desktop_driver import host, session
from desktop_driver.protocol import ProtocolError
from desktop_driver.session import close_session, launch_session, session_request


def test_launch_owns_unique_profile_and_close_is_idempotent() -> None:
    first = launch_session(offscreen=True, timeout=15)
    second = launch_session(offscreen=True, timeout=15)
    try:
        assert first.profile_dir != second.profile_dir
        assert first.profile_dir.exists() and second.profile_dir.exists()
        assert first.metadata_path != second.metadata_path
        settings_files = list(first.profile_dir.rglob("*.ini"))
        assert settings_files
        assert "download=false" in settings_files[0].read_text(encoding="utf-8").lower()
        assert session_request(first.metadata_path, "state")["ok"]
        assert session_request(second.metadata_path, "state")["ok"]
    finally:
        close_session(first.metadata_path)
        close_session(second.metadata_path)
    assert not first.profile_dir.exists()
    assert not second.profile_dir.exists()
    close_session(first.metadata_path)


def test_launch_accepts_a_token_that_looks_like_an_option(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session.secrets, "token_urlsafe", lambda size: "-" + "a" * size)
    handle = launch_session(offscreen=True, timeout=15)
    try:
        assert session_request(handle.metadata_path, "state")["ok"]
    finally:
        close_session(handle.metadata_path)


def test_metadata_authenticates_before_dispatch_and_dead_session_fails(tmp_path: Path) -> None:
    with pytest.raises(ProtocolError):
        session_request(tmp_path / "missing.json", "state")


@pytest.fixture
def unrelated_process() -> Iterator[subprocess.Popen[bytes]]:
    """A live process that merely owns the PID recorded in stale metadata."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    yield process
    process.kill()
    process.wait()


def _write_session(folder: Path, data: dict[str, object]) -> Path:
    folder.mkdir()
    metadata = folder / "session.json"
    metadata.write_text(json.dumps(data), encoding="utf-8")
    return metadata


def test_close_never_signals_a_pid_it_cannot_authenticate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    unrelated_process: subprocess.Popen[bytes],
) -> None:
    monkeypatch.setattr(session, "_EXIT_WAIT_SECONDS", 0)
    metadata = _write_session(tmp_path / "s", {"pid": unrelated_process.pid})

    with pytest.raises(ProtocolError, match="did not close"):
        close_session(metadata)

    assert metadata.exists()
    with pytest.raises(subprocess.TimeoutExpired):
        unrelated_process.wait(timeout=1)


def test_close_cleans_up_dead_host_whose_pid_was_reused(
    tmp_path: Path, unrelated_process: subprocess.Popen[bytes],
) -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    metadata = _write_session(
        tmp_path / "s", {"pid": unrelated_process.pid, "port": port, "token": "t"})

    close_session(metadata)

    assert not metadata.parent.exists()
    with pytest.raises(subprocess.TimeoutExpired):
        unrelated_process.wait(timeout=1)


def test_close_keeps_the_folder_of_a_file_that_is_not_a_session(tmp_path: Path) -> None:
    metadata = _write_session(tmp_path / "s", {"name": "other"})

    with pytest.raises(ProtocolError, match="did not close"):
        close_session(metadata)

    assert metadata.exists()


def test_host_exits_itself_when_its_window_thread_ignores_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exited = threading.Event()
    monkeypatch.setattr(host, "SHUTDOWN_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(host.os, "_exit", lambda code: exited.set())
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), host._Handler)
    server.daemon_threads = True
    server.token = "t"
    hung_signal = SimpleNamespace(emit=lambda request, reply: None)
    server.dispatch = SimpleNamespace(requested=hung_signal)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.create_connection(server.server_address, timeout=3) as client:
            client.sendall(b'{"token":"t","command":"close"}\n')
            assert exited.wait(3)
    finally:
        server.shutdown()
        server.server_close()


def test_host_rejects_bad_token_before_dispatch() -> None:
    handle = launch_session(offscreen=True, timeout=15)
    try:
        metadata = json.loads(handle.metadata_path.read_text(encoding="utf-8"))
        with socket.create_connection(("127.0.0.1", metadata["port"]), timeout=3) as client:
            client.sendall(b'{"token":"wrong","command":"close"}\n')
            response = json.loads(client.makefile("rb").readline())
        assert response == {"ok": False, "error": "authentication failed"}
        assert session_request(handle.metadata_path, "state")["ok"]
    finally:
        close_session(handle.metadata_path)


def test_sessions_use_different_tokens_and_settings_namespaces() -> None:
    first = launch_session(offscreen=True, timeout=15)
    second = launch_session(offscreen=True, timeout=15)
    try:
        one = json.loads(first.metadata_path.read_text(encoding="utf-8"))
        two = json.loads(second.metadata_path.read_text(encoding="utf-8"))
        assert one["token"] != two["token"]
        assert one["profile_dir"] != two["profile_dir"]
        assert one["pid"] != two["pid"]
    finally:
        close_session(first.metadata_path)
        close_session(second.metadata_path)


def test_live_session_types_calculations_reads_rows_and_reports_state() -> None:
    handle = launch_session(offscreen=True, timeout=15)
    try:
        initial = session_request(handle.metadata_path, "read")
        assert initial["ok"]
        assert initial["snapshot"]["input_text"] == ""
        typed = session_request(handle.metadata_path, "type", text="2 + 3\n\n4")
        assert typed["ok"]
        snapshot = typed["snapshot"]
        assert snapshot["input_text"] == "2 + 3\n\n4"
        assert [row["number"] for row in snapshot["rows"]] == [1, 2, 3]
        assert snapshot["rows"][0]["result_text"] == "5"
        assert snapshot["rows"][1]["result_text"] == ""
        assert snapshot["rows"][2]["result_text"] == "4"
        state = session_request(handle.metadata_path, "command", text="/window-on-top on")
        assert state["ok"]
        assert state["state"]["on_top"] and state["state"]["on_top_flag"]
        assert state["state"]["saved_on_top"]
        assert state["state"]["backend"] == "offscreen"
    finally:
        close_session(handle.metadata_path)


def test_screenshot_reset_and_offline_currency_cleanup() -> None:
    handle = launch_session(offscreen=True, timeout=15)
    screenshot = handle.profile_dir / "capture.png"
    try:
        session_request(handle.metadata_path, "type", text="2 + 3")
        captured = session_request(handle.metadata_path, "screenshot", target="main",
                                   path=str(screenshot))
        assert captured["ok"] and captured["screenshot"]["backend"] == "offscreen"
        assert screenshot.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        reset = session_request(handle.metadata_path, "reset")
        assert reset["ok"] and reset["snapshot"]["input_text"] == ""
        currency = session_request(handle.metadata_path, "command", text="/currency-rates on")
        assert currency["ok"]
        conversion = session_request(handle.metadata_path, "type", text="10 usd in eur")
        assert conversion["ok"]
        assert conversion["snapshot"]["result_text"].lower() == "no rate yet"
    finally:
        close_session(handle.metadata_path)
    assert not handle.profile_dir.exists()


def test_wrapper_runs_complete_lifecycle_from_outside_checkout(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    wrapper = root / "tools" / "calculator_ui.bat"
    source = tmp_path / "input with spaces.txt"
    source.write_text("2 + 3\n$sum", encoding="utf-8")
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"

    def invoke(*args: str) -> dict[str, object]:
        completed = subprocess.run(["cmd", "/c", "call", str(wrapper), *args], cwd=tmp_path,
                                   env=env, capture_output=True, text=True, timeout=90)
        assert completed.returncode == 0, completed.stderr + completed.stdout
        return json.loads(json.loads(completed.stdout)["result"])

    launched = invoke("launch", "--offscreen")
    session = str(launched["session"])
    try:
        typed = invoke("type", "--session", session, "--file", str(source))
        assert typed["snapshot"]["input_text"] == "2 + 3\n$sum"
        command = invoke("command", "--session", session, "--text", "/window-on-top on")
        assert command["state"]["saved_on_top"] is True
        invoke("click", "--session", session, "--target", "input", "--x", "10", "--y", "10")
        invoke("key", "--session", session, "--target", "input", "--chord", "End")
        invoke("command", "--session", session, "--text", "/help")
        help_text = invoke("read", "--session", session, "--target", "help")
        assert "Dates" in help_text["text"]
        invoke("key", "--session", session, "--target", "help", "--chord", "PageDown")
        help_capture = tmp_path / "help capture.png"
        assert invoke("screenshot", "--session", session, "--target", "help",
                      "--path", str(help_capture))["screenshot"]["height"] > 0
        state = invoke("state", "--session", session)
        assert state["state"]["backend"] == "offscreen"
        screenshot = tmp_path / "main capture.png"
        assert invoke("screenshot", "--session", session, "--target", "main",
                      "--path", str(screenshot))["screenshot"]["width"] > 0
        assert screenshot.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert invoke("reset", "--session", session)["snapshot"]["input_text"] == ""
    finally:
        invoke("close", "--session", session)


def test_watcher_declaration_and_integration_runner_are_wired() -> None:
    root = Path(__file__).resolve().parents[1]
    declaration = json.loads((root / "tools" / "tickets-watcher.json").read_text())
    assert declaration["desktop_ui_driver"] == {
        "command": "tools/calculator_ui.bat", "doc": "docs/DESKTOP_UI_DRIVER.md"
    }
    for relative in declaration["desktop_ui_driver"].values():
        path = root / relative
        assert path.is_file() and not path.is_symlink()
    runner = (root / "tools" / "run_integration_tests.bat").read_text()
    assert "tests/test_integration_desktop_driver.py" in runner
    assert "project_id" in declaration and "analysis_commands" in declaration


@pytest.mark.skipif(os.name != "nt", reason="native window case is for Windows analysis")
def test_wrapper_native_backend_can_launch_read_and_close(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    wrapper = root / "tools" / "calculator_ui.bat"
    env = os.environ.copy()

    def invoke(*args: str) -> dict[str, object]:
        completed = subprocess.run(["cmd", "/c", "call", str(wrapper), *args], cwd=tmp_path,
                                   env=env, capture_output=True, text=True, timeout=90)
        assert completed.returncode == 0, completed.stderr + completed.stdout
        return json.loads(json.loads(completed.stdout)["result"])

    launched = invoke("launch")
    session = str(launched["session"])
    try:
        assert invoke("state", "--session", session)["state"]["backend"] == "native"
    finally:
        invoke("close", "--session", session)
