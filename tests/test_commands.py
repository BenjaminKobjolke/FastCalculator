"""Unit tests for the Qt-free slash-command logic (`gui/commands.py`).

Clipboard text builders (`build_copy_text`, `last_result_text`) are covered in
`tests/test_copy_text.py`.
"""

from __future__ import annotations

import pytest

from gui.commands import (
    command_at,
    common_prefix,
    parse_command,
    parse_command_line,
    suggest,
)


def test_command_at_start_of_line() -> None:
    assert command_at("/cle", 4) == "/cle"


def test_command_at_mid_line() -> None:
    assert command_at("105+ /pas", 9) == "/pas"


def test_command_at_no_space_before_slash() -> None:
    assert command_at("81+/pas", 7) == "/pas"


@pytest.mark.parametrize(
    "text",
    [
        "12 km/h", "6:20 /km in km/h", "total/h", "rent/a", "10/e",
        "100/c", "100/r", "100/5", "10/exit", "rent/about", "(10)/help",
        "name_1/help", "gr\u00f6\u00dfe/a", "value]/help", "value}/help",
    ],
)
def test_command_at_operand_slash_is_not_a_command(text: str) -> None:
    assert command_at(text, len(text)) is None


@pytest.mark.parametrize("text, expected", [("/h", "/h"), ("total /h", "/h"),
    ("105+ /pas", "/pas"), ("81+/pas", "/pas"),
    ("81+/paste-last-result", "/paste-last-result"),
    ("2000+$su", "$su"), ("10/$su", "$su")])
def test_command_at_keeps_command_and_dollar_tokens(text: str, expected: str) -> None:
    assert command_at(text, len(text)) == expected


def test_command_at_full_command_mid_line() -> None:
    text = "price = /paste-last-result"
    assert command_at(text, len(text)) == "/paste-last-result"


def test_command_at_non_slash_word_is_none() -> None:
    assert command_at("5 + 5", 5) is None


def test_command_at_trailing_space_is_none() -> None:
    assert command_at("/copy ", 6) is None


def test_command_at_empty_is_none() -> None:
    assert command_at("", 0) is None


def test_suggest_single_letter_matches_all() -> None:
    assert suggest("/c") == ["/clear", "/copy", "/copy-last", "/currency-rates"]


def test_suggest_exit() -> None:
    assert suggest("/e") == ["/exit"]


def test_release_notes_command_suggests_and_parses() -> None:
    assert suggest("/r") == ["/release-notes", "/round"]
    assert parse_command("/release-notes") == "/release-notes"


def test_currency_rates_command_suggests_and_parses_argument() -> None:
    assert suggest("/currency-r") == ["/currency-rates"]
    assert parse_command_line("/currency-rates on") == ("/currency-rates", "on")
    assert parse_command_line("/currency-rates off") == ("/currency-rates", "off")
    assert parse_command_line("/currency-rates") == ("/currency-rates", "")


def test_suggest_round() -> None:
    assert suggest("/ro") == ["/round"]


def test_parse_command_line_round() -> None:
    assert parse_command_line("/round 2") == ("/round", "2")
    assert parse_command_line("/round off") == ("/round", "off")
    assert parse_command_line("/round") == ("/round", "")


def test_suggest_help() -> None:
    assert suggest("/h") == ["/help"]


def test_parse_command_exact_help() -> None:
    assert parse_command("/help") == "/help"


def test_suggest_paste_last_result() -> None:
    assert suggest("/p") == ["/paste-last-result"]


def test_common_prefix_window_family_extends_to_dash() -> None:
    assert common_prefix(suggest("/win")) == "/window-"


def test_window_on_top_command_is_discoverable_and_parsed() -> None:
    assert suggest("/window-on") == ["/window-on-top"]
    assert parse_command("/window-on-top") == "/window-on-top"
    assert parse_command_line("/window-on-top on") == ("/window-on-top", "on")
    assert parse_command_line("/window-on-top off") == ("/window-on-top", "off")
    assert parse_command_line("/window-on-topx") is None


def test_window_on_top_keeps_ambiguous_window_prefix_correct() -> None:
    assert common_prefix(suggest("/window-o")) == "/window-o"


def test_common_prefix_copy_family_cannot_extend() -> None:
    # LCP already equals what's typed -> Tab opens the list instead of filling.
    assert common_prefix(suggest("/c")) == "/c"


def test_common_prefix_single_match_is_full_command() -> None:
    assert common_prefix(suggest("/e")) == "/exit"


def test_common_prefix_empty() -> None:
    assert common_prefix([]) == ""


def test_common_prefix_copy_narrowed() -> None:
    assert common_prefix(suggest("/copy")) == "/copy"


def test_parse_command_exact_paste_last_result() -> None:
    assert parse_command("/paste-last-result") == "/paste-last-result"


def test_parse_command_exact_exit() -> None:
    assert parse_command("/exit") == "/exit"


def test_suggest_narrows_to_copy_family() -> None:
    assert suggest("/copy") == ["/copy", "/copy-last"]


def test_suggest_unknown_prefix_is_empty() -> None:
    assert suggest("/x") == []


def test_suggest_without_leading_slash_is_empty() -> None:
    assert suggest("5 + 5") == []
    assert suggest("") == []


def test_suggest_is_case_insensitive() -> None:
    assert suggest("/CL") == ["/clear"]


def test_suggest_full_command_still_suggests_itself() -> None:
    assert suggest("/clear") == ["/clear"]


def test_parse_command_trims_whitespace() -> None:
    assert parse_command("  /clear ") == "/clear"


def test_parse_command_rejects_partial() -> None:
    assert parse_command("/copyx") is None
    assert parse_command("/cop") is None


def test_parse_command_line_with_arg() -> None:
    assert parse_command_line("/window-opacity 80") == ("/window-opacity", "80")


def test_parse_command_line_no_arg() -> None:
    assert parse_command_line("/window-title") == ("/window-title", "")


def test_parse_command_line_non_command() -> None:
    assert parse_command_line("5 + 5") is None
    assert parse_command_line("100/5") is None


def test_parse_command_line_unknown_slash() -> None:
    assert parse_command_line("/nope 1") is None


def test_parse_command_line_is_case_insensitive() -> None:
    assert parse_command_line("/WINDOW-OPACITY 80") == ("/window-opacity", "80")


def test_suggest_window_family() -> None:
    assert suggest("/window") == [
        "/window-opacity",
        "/window-on-top",
        "/window-title",
        "/window-background-color",
        "/window-font-color",
        "/window-theme",
        "/window-margin",
        "/window-highlighting",
        "/window-number-color",
        "/window-operator-color",
        "/window-function-color",
        "/window-variable-color",
        "/window-inline-color",
        "/window-bars",
    ]


def test_suggest_syntax_color_family() -> None:
    # /window-op* is shared with /window-opacity, so disambiguation needs a 4th char.
    assert suggest("/window-n") == ["/window-number-color"]
    assert suggest("/window-ope") == ["/window-operator-color"]
    assert suggest("/window-fu") == ["/window-function-color"]
    assert suggest("/window-v") == ["/window-variable-color"]
    assert suggest("/window-h") == ["/window-highlighting"]
    assert suggest("/window-i") == ["/window-inline-color"]


def test_parse_command_line_inline_color() -> None:
    assert parse_command_line("/window-inline-color #ffb86c") == (
        "/window-inline-color",
        "#ffb86c",
    )


def test_parse_command_line_syntax_color() -> None:
    assert parse_command_line("/window-number-color #ffb86c") == (
        "/window-number-color",
        "#ffb86c",
    )


def test_parse_command_line_highlighting_toggle() -> None:
    assert parse_command_line("/window-highlighting off") == ("/window-highlighting", "off")


def test_window_bars_command_is_discoverable_and_parsed() -> None:
    assert suggest("/window-b") == ["/window-background-color", "/window-bars"]
    assert parse_command_line("/window-bars on") == ("/window-bars", "on")
    assert parse_command_line("/window-bars OFF") == ("/window-bars", "OFF")
    assert parse_command_line("/window-bars") == ("/window-bars", "")


def test_parse_command_line_margin() -> None:
    assert parse_command_line("/window-margin 12") == ("/window-margin", "12")


def test_suggest_margin() -> None:
    assert suggest("/window-m") == ["/window-margin"]


def test_parse_command_line_color_with_hex() -> None:
    assert parse_command_line("/window-background-color #282a36") == (
        "/window-background-color",
        "#282a36",
    )


def test_suggest_font_color() -> None:
    # /window-f is shared with /window-function-color, so it needs a 4th char.
    assert suggest("/window-fo") == ["/window-font-color"]


def test_parse_command_exact_copy() -> None:
    assert parse_command("/copy") == "/copy"


def test_parse_command_non_command_line() -> None:
    assert parse_command("5 mal 5") is None


def test_suggest_info() -> None:
    assert "/info" in suggest("/i")
    assert suggest("/in") == ["/info"]


def test_suggest_about() -> None:
    assert suggest("/a") == ["/about"]


def test_parse_command_info() -> None:
    assert parse_command("/info") == "/info"


def test_parse_command_about() -> None:
    assert parse_command("/about") == "/about"
