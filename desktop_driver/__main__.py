"""Command-line entry point for the checkout-only desktop driver."""

from __future__ import annotations

import json
import sys

from app_logger import AppLogger
from desktop_driver.protocol import ProtocolError, encode_response, parse_args
from desktop_driver.session import close_session, launch_session, session_request

_LOGGER = AppLogger.get(__name__)


def main() -> int:
    """Run one bounded command and emit exactly one protocol response."""
    try:
        request = parse_args()
        if request.command == "launch":
            handle = launch_session(today=request.today, language=request.language,
                                    offscreen=request.offscreen)
            snapshot = session_request(handle.metadata_path, "read")
            result = json.dumps({"session": str(handle.metadata_path), "ready": True,
                                 "backend": "offscreen" if request.offscreen else "native",
                                 "snapshot": snapshot.get("snapshot"),
                                 "state": snapshot.get("state")})
        else:
            if request.session is None:
                raise ProtocolError("session is required")
            metadata = __import__("pathlib").Path(request.session)
            if request.command == "close":
                close_session(metadata)
                result = json.dumps({"closed": True})
            else:
                reply = session_request(metadata, request.command, text=request.text,
                                        target=request.target, chord=request.chord,
                                        x=request.x, y=request.y, path=request.path)
                if not reply.get("ok"):
                    raise ProtocolError(str(reply.get("error", "session command failed")))
                result = json.dumps(reply)
        response = encode_response(request.request_id, True, result=result)
        exit_code = 0
    except ProtocolError as error:
        _LOGGER.warning("Invalid desktop driver request: %s", error)
        response = encode_response("cli", False, error=str(error))
        exit_code = 2
    sys.stdout.write(response + "\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
