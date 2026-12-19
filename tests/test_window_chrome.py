"""Tests for persisted title, opacity and always-on-top preferences."""

from __future__ import annotations

from typing import cast
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QInputDialog

from gui.frameless_win import FramelessWindow
from gui.window_chrome import WindowChrome


def _chrome(
    values: dict[str, object] | None = None,
) -> tuple[WindowChrome, MagicMock, MagicMock]:
    stored = values if values is not None else {}
    settings = MagicMock(spec=QSettings)
    settings.value.side_effect = lambda key, default=None, **kwargs: stored.get(key, default)
    settings.setValue.side_effect = lambda key, value: stored.__setitem__(key, value)
    window = MagicMock(spec=FramelessWindow)
    window.is_on_top = False
    window.is_frameless = False
    window.windowOpacity.return_value = 1.0
    window.set_stays_on_top.side_effect = lambda enabled, **kwargs: setattr(
        window, "is_on_top", enabled
    )
    chrome = WindowChrome(cast(FramelessWindow, window), cast(QSettings, settings))
    return chrome, window, settings


def test_restore_defaults_title_visible_and_on_top_off() -> None:
    chrome, window, _ = _chrome()

    chrome.restore()

    window.set_frameless.assert_called_once_with(False, reshow=False)
    window.set_stays_on_top.assert_called_once_with(False, reshow=False)


def test_restore_keeps_saved_hidden_title() -> None:
    chrome, window, _ = _chrome({"window/frameless": True})

    chrome.restore()

    window.set_frameless.assert_called_once_with(True, reshow=False)


def test_restore_saved_on_top_and_clamped_opacity() -> None:
    chrome, window, _ = _chrome({"window/on_top": True, "window/opacity": 120})

    chrome.restore()

    window.set_stays_on_top.assert_called_once_with(True, reshow=False)
    window.setWindowOpacity.assert_called_once_with(1.0)


def test_on_top_bare_command_toggles_and_persists_boolean() -> None:
    chrome, window, settings = _chrome()

    chrome.set_on_top("")
    window.set_stays_on_top.assert_called_once_with(True)
    settings.setValue.assert_called_once_with("window/on_top", True)


def test_on_top_explicit_values_are_trimmed_case_insensitive_and_idempotent() -> None:
    chrome, window, settings = _chrome()
    window.is_on_top = True

    chrome.set_on_top(" OFF ")
    chrome.set_on_top("off")
    chrome.set_on_top("On")

    assert window.set_stays_on_top.call_args_list == [
        ((False,), {}),
        ((True,), {}),
    ]
    assert settings.setValue.call_args_list == [
        (("window/on_top", False), {}),
        (("window/on_top", False), {}),
        (("window/on_top", True), {}),
    ]


def test_on_top_invalid_or_extra_arguments_leave_state_and_setting_alone() -> None:
    chrome, window, settings = _chrome()
    window.is_on_top = True

    chrome.set_on_top("maybe")
    chrome.set_on_top("on extra")

    window.set_stays_on_top.assert_not_called()
    settings.setValue.assert_not_called()


def test_title_toggle_persists_and_opacity_clamps_and_persists() -> None:
    chrome, window, settings = _chrome({"window/frameless": True})
    window.is_frameless = True

    chrome.toggle_title()
    chrome.set_opacity("5")

    window.set_frameless.assert_called_once_with(False)
    window.setWindowOpacity.assert_called_once_with(0.1)
    assert settings.setValue.call_args_list == [
        (("window/frameless", False), {}),
        (("window/opacity", 10), {}),
    ]


def test_invalid_opacity_and_cancelled_dialog_do_not_change_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chrome, window, settings = _chrome()

    chrome.set_opacity("oops")
    monkeypatch.setattr(QInputDialog, "getInt", lambda *args: (75, False))
    chrome.set_opacity("")

    window.setWindowOpacity.assert_not_called()
    settings.setValue.assert_not_called()
