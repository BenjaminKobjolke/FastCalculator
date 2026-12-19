"""Keyboard integration coverage for inline command recognition."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from gui.command_edit import CommandEdit
from gui.commands import PASTE_LAST_RESULT_COMMAND


@pytest.fixture
def command_edit(qapp: QApplication) -> Iterator[tuple[CommandEdit, list[str]]]:
    """A focused editor in a real parent (the menu overlay needs one), plus the
    commands it emitted. No MainWindow, so `/exit` is only recorded."""
    parent = QWidget()
    edit = CommandEdit()
    edit.setParent(parent)
    parent.resize(500, 300)
    parent.show()
    edit.setFocus()
    emitted: list[str] = []
    edit.command_entered.connect(emitted.append)
    qapp.processEvents()
    try:
        yield edit, emitted
    finally:
        parent.close()
        parent.deleteLater()
        qapp.processEvents()


def _assert_no_suggestions(edit: CommandEdit) -> None:
    assert edit._ghost_matches == []
    assert edit._ghost_suffix() == ""
    assert not edit._menu_open
    assert edit._menu_overlay is None or edit._menu_overlay.isHidden()


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
@pytest.mark.parametrize(
    "text",
    [
        "12 km/h",
        "6:20 /km in km/h",
        "total/h",
        "rent/a",
        "10/e",
        "100/c",
        "100/r",
        "10/exit",
        "(10)/help",
    ],
)
def test_operand_slash_enter_keeps_text_and_adds_line(
    command_edit: tuple[CommandEdit, list[str]], key: Qt.Key, text: str
) -> None:
    edit, emitted = command_edit
    QTest.keyClicks(edit, text)
    _assert_no_suggestions(edit)

    QTest.keyClick(edit, key)
    assert edit.toPlainText() == text + "\n"
    assert emitted == []
    _assert_no_suggestions(edit)


@pytest.mark.parametrize(
    "text, ghost, command, remaining",
    [
        ("/h", "elp", "/help", ""),
        ("/help", "", "/help", ""),
        ("total /h", "elp", "/help", "total "),
        ("105+ /pas", "te-last-result", PASTE_LAST_RESULT_COMMAND, "105+ "),
        ("81+/pas", "te-last-result", PASTE_LAST_RESULT_COMMAND, "81+"),
        ("105+ /paste-last-result", "", PASTE_LAST_RESULT_COMMAND, "105+ "),
        ("81+/paste-last-result", "", PASTE_LAST_RESULT_COMMAND, "81+"),
    ],
)
def test_command_enter_dispatches_and_keeps_preceding_text(
    command_edit: tuple[CommandEdit, list[str]],
    text: str,
    ghost: str,
    command: str,
    remaining: str,
) -> None:
    edit, emitted = command_edit
    QTest.keyClicks(edit, text)
    assert edit._ghost_matches == [command]
    assert edit._ghost_suffix() == ghost

    QTest.keyClick(edit, Qt.Key.Key_Return)
    assert emitted == [command]
    assert edit.toPlainText() == remaining
    _assert_no_suggestions(edit)


def test_variable_completes_and_adds_line(
    command_edit: tuple[CommandEdit, list[str]],
) -> None:
    edit, emitted = command_edit
    QTest.keyClicks(edit, "2000+$su")
    assert edit._ghost_matches == ["$sum"]
    assert edit._ghost_suffix() == "m"

    QTest.keyClick(edit, Qt.Key.Key_Return)
    assert edit.toPlainText() == "2000+$sum\n"
    assert emitted == []
    _assert_no_suggestions(edit)


def test_ambiguous_menu_clears_when_the_slash_becomes_a_division(
    command_edit: tuple[CommandEdit, list[str]],
) -> None:
    edit, emitted = command_edit
    QTest.keyClicks(edit, "/c")
    QTest.keyClick(edit, Qt.Key.Key_Return)
    assert edit.toPlainText() == "/c"
    assert {"/clear", "/copy"} <= set(edit._ghost_matches)
    assert edit._menu_open
    assert edit._menu_overlay is not None and edit._menu_overlay.isVisible()

    QTest.keyClick(edit, Qt.Key.Key_Home)
    QTest.keyClicks(edit, "100")
    QTest.keyClick(edit, Qt.Key.Key_End)
    assert edit.toPlainText() == "100/c"
    _assert_no_suggestions(edit)

    QTest.keyClick(edit, Qt.Key.Key_Return)
    assert edit.toPlainText() == "100/c\n"
    assert emitted == []


def test_menu_navigation_wraps_and_escape_closes_then_clears(
    command_edit: tuple[CommandEdit, list[str]],
) -> None:
    edit, _ = command_edit
    QTest.keyClicks(edit, "/c")
    QTest.keyClick(edit, Qt.Key.Key_Down)
    assert edit._menu_open
    assert edit._ghost_index == 0
    QTest.keyClick(edit, Qt.Key.Key_Up)
    assert edit._ghost_index == len(edit._ghost_matches) - 1
    QTest.keyClick(edit, Qt.Key.Key_Down)
    assert edit._ghost_index == 0
    QTest.keyClick(edit, Qt.Key.Key_Escape)
    assert not edit._menu_open and edit._ghost_matches
    QTest.keyClick(edit, Qt.Key.Key_Escape)
    _assert_no_suggestions(edit)


def test_tab_completes_common_prefix_then_selected_match(
    command_edit: tuple[CommandEdit, list[str]],
) -> None:
    edit, _ = command_edit
    QTest.keyClicks(edit, "/c")
    QTest.keyClick(edit, Qt.Key.Key_Tab)
    assert edit._menu_open
    QTest.keyClick(edit, Qt.Key.Key_Down)
    selected = edit._ghost_matches[edit._ghost_index]
    QTest.keyClick(edit, Qt.Key.Key_Tab)
    assert edit.toPlainText() == selected
    _assert_no_suggestions(edit)


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_argument_command_dispatch_and_plain_newline_fallback(
    command_edit: tuple[CommandEdit, list[str]], key: Qt.Key
) -> None:
    edit, emitted = command_edit
    QTest.keyClicks(edit, "/window-opacity 80")
    QTest.keyClick(edit, key)
    assert emitted == ["/window-opacity 80"]
    assert edit.toPlainText() == ""
    QTest.keyClicks(edit, "ordinary")
    QTest.keyClick(edit, key)
    assert edit.toPlainText() == "ordinary\n"
