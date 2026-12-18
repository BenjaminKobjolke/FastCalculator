"""Typed command boundary and bounded JSON protocol for the desktop driver."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final, Never

MAX_REQUEST_BYTES: Final = 1_048_576
MAX_TEXT_CHARACTERS: Final = 100_000
STARTUP_TIMEOUT_SECONDS: Final = 20
COMMAND_TIMEOUT_SECONDS: Final = 10
SHUTDOWN_TIMEOUT_SECONDS: Final = 5
_WIDGET_TARGETS: Final = ("input", "help")
_WINDOW_TARGETS: Final = ("main", "help")
VALID_CHORDS: Final = frozenset(
    {"Return", "Enter", "Tab", "Escape", "Up", "Down", "Left", "Right", "Home", "End",
     "Ctrl+A", "Ctrl+C", "Ctrl+V", "Ctrl+X", "Ctrl+Z", "Ctrl+Y", "Shift+Return",
     "PageUp", "PageDown"}
)
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class ProtocolError(ValueError):
    """Invalid command or serialized request."""


@dataclass(frozen=True, slots=True)
class DriverRequest:
    request_id: str
    command: str
    session: str | None = None
    text: str | None = None
    target: str | None = None
    chord: str | None = None
    x: int | None = None
    y: int | None = None
    path: str | None = None
    today: date | None = None
    language: str = "en"
    offscreen: bool = False


@dataclass(frozen=True, slots=True)
class DriverResponse:
    request_id: str
    ok: bool
    result: str | None = None
    error: str | None = None


def encode_response(
    request_id: str, ok: bool, result: str | None = None, error: str | None = None
) -> str:
    """Encode a stable one-line response for stdout."""
    response = DriverResponse(request_id, ok, result, error)
    return json.dumps(
        {"id": response.request_id, "ok": response.ok, "result": response.result,
         "error": response.error},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def decode_request(payload: str) -> DriverRequest:
    """Decode and validate one bounded newline-delimited request."""
    if len(payload.encode("utf-8")) > MAX_REQUEST_BYTES:
        raise ProtocolError("request size exceeds limit")
    try:
        raw = json.loads(payload)
    except (json.JSONDecodeError, UnicodeEncodeError) as error:
        raise ProtocolError("malformed JSON request") from error
    if not isinstance(raw, dict):
        raise ProtocolError("request must be a JSON object")
    request_id = raw.get("id")
    if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
        raise ProtocolError("invalid request id")
    command = raw.get("command")
    if not isinstance(command, str) or command not in _COMMANDS:
        raise ProtocolError("invalid command")
    text = raw.get("text")
    if text is not None and (not isinstance(text, str) or len(text) > MAX_TEXT_CHARACTERS):
        raise ProtocolError("invalid or oversized text")
    return DriverRequest(request_id=request_id, command=command, text=text)


_COMMANDS = frozenset(
    {"launch", "type", "key", "command", "click", "read", "state", "screenshot", "reset", "close"}
)


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        raise ProtocolError(message)


def _validate_date(value: str | None) -> date | None:
    if value is None:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ProtocolError("invalid date; expected YYYY-MM-DD") from error
    if parsed.isoformat() != value:
        raise ProtocolError("invalid date; expected YYYY-MM-DD")
    return parsed


def _parser() -> _ArgumentParser:
    parser = _ArgumentParser(prog="calculator-ui", add_help=True)
    commands = parser.add_subparsers(dest="command", required=True)
    launch = commands.add_parser("launch")
    launch.add_argument("--today")
    launch.add_argument("--language", choices=("en", "de"), default="en")
    launch.add_argument("--offscreen", action="store_true")
    command_names = (
        "type", "key", "command", "click", "read", "state", "screenshot", "reset", "close"
    )
    for name in command_names:
        sub = commands.add_parser(name)
        if name != "close":
            sub.add_argument("--session", required=True)
        else:
            sub.add_argument("--session", required=True)
        if name in {"type", "command"}:
            if name == "type":
                source = sub.add_mutually_exclusive_group(required=True)
                source.add_argument("--text")
                source.add_argument("--file")
            else:
                sub.add_argument("--text", required=True)
        if name == "key":
            sub.add_argument("--target", required=True, choices=_WIDGET_TARGETS)
            sub.add_argument("--chord", required=True)
        if name == "click":
            sub.add_argument("--target", required=True, choices=_WIDGET_TARGETS)
            sub.add_argument("--x", required=True, type=int)
            sub.add_argument("--y", required=True, type=int)
        if name in {"read", "screenshot"}:
            sub.add_argument("--target", choices=_WINDOW_TARGETS,
                              default="main" if name == "read" else None,
                              required=name == "screenshot")
        if name == "screenshot":
            sub.add_argument("--path", required=True)
    return parser


def parse_args(argv: list[str] | None = None) -> DriverRequest:
    """Parse a public CLI invocation into a validated immutable request."""
    args = vars(_parser().parse_args(argv))
    command = args["command"]
    if command == "launch":
        return DriverRequest(command=command, request_id="cli", today=_validate_date(args["today"]),
                             language=args["language"], offscreen=args["offscreen"])
    chord = args.get("chord")
    if chord is not None and chord not in VALID_CHORDS:
        raise ProtocolError("invalid chord")
    text = args.get("text")
    if args.get("file"):
        try:
            text = Path(args["file"]).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise ProtocolError("unable to read UTF-8 input file") from error
    if text is not None and len(text) > MAX_TEXT_CHARACTERS:
        raise ProtocolError("text exceeds limit")
    return DriverRequest("cli", command, args.get("session"), text, args.get("target"), chord,
                         args.get("x"), args.get("y"), args.get("path"))
