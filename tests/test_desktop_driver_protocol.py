from __future__ import annotations

import json

import pytest

from desktop_driver.protocol import (
    MAX_REQUEST_BYTES,
    ProtocolError,
    decode_request,
    encode_response,
    parse_args,
)


def test_round_trip_unicode_and_literal_aggregate_text() -> None:
    request = decode_request(
        json.dumps({"id": "r1", "command": "type", "text": "Grüße\n$sum"})
    )

    assert request.request_id == "r1"
    assert request.text == "Grüße\n$sum"
    assert json.loads(encode_response(request.request_id, True)) == {
        "id": "r1",
        "ok": True,
        "result": None,
        "error": None,
    }


@pytest.mark.parametrize("payload", ["{", "[]", "null", '{"command":4}'])
def test_rejects_malformed_or_wrong_shaped_payload(payload: str) -> None:
    with pytest.raises(ProtocolError):
        decode_request(payload)


def test_rejects_oversized_payload() -> None:
    with pytest.raises(ProtocolError, match="size"):
        decode_request(" " * (MAX_REQUEST_BYTES + 1))


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["launch", "--today", "2025-02-30"], "date"),
        (["launch", "--language", "fr"], "language"),
        (["type", "--session", "s", "--text", "x", "--file", "f"], "not allowed"),
        (["key", "--session", "s", "--target", "other", "--chord", "Enter"], "target"),
        (["key", "--session", "s", "--target", "input", "--chord", "Meta+Hack"], "chord"),
        (["read", "--session", "s", "--target", "other"], "target"),
        (["key", "--session", "s", "--target", "main", "--chord", "End"], "target"),
        (["click", "--session", "s", "--target", "main", "--x", "1", "--y", "2"], "target"),
        (["read", "--session", "s", "--target", "input"], "target"),
        (["screenshot", "--session", "s", "--target", "input", "--path", "o.png"], "target"),
    ],
)
def test_cli_validation_errors_are_structured(args: list[str], message: str) -> None:
    with pytest.raises(ProtocolError, match=message):
        parse_args(args)


def test_all_contract_commands_parse() -> None:
    commands = [
        ["launch"], ["type", "--session", "s", "--text", "$sum"],
        ["key", "--session", "s", "--target", "input", "--chord", "Return"],
        ["command", "--session", "s", "--text", "/help"],
        ["click", "--session", "s", "--target", "input", "--x", "1", "--y", "2"],
        ["read", "--session", "s"], ["state", "--session", "s"],
        ["screenshot", "--session", "s", "--target", "main", "--path", "out.png"],
        ["reset", "--session", "s"], ["close", "--session", "s"],
    ]

    assert [parse_args(args).command for args in commands] == [
        "launch", "type", "key", "command", "click", "read", "state",
        "screenshot", "reset", "close",
    ]


def test_type_file_reads_utf8_data(tmp_path) -> None:
    source = tmp_path / "lines.txt"
    source.write_text("München\n$sum", encoding="utf-8")

    request = parse_args(["type", "--session", "s", "--file", str(source)])

    assert request.text == "München\n$sum"
