"""Unit tests for the frame-hiding decision (`gui/frameless_win.py`).

Pure logic only — no QApplication or real window needed, so this runs
headless on any platform.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from gui.frameless_win import FramelessWindow, _WM_NCCALCSIZE, swallow_nccalcsize


def test_swallow_when_frameless_and_nccalcsize() -> None:
    assert swallow_nccalcsize(True, _WM_NCCALCSIZE, wparam=1) is True


def test_keep_when_not_frameless() -> None:
    assert swallow_nccalcsize(False, _WM_NCCALCSIZE, wparam=1) is False


def test_keep_other_messages() -> None:
    assert swallow_nccalcsize(True, 0x0001, wparam=1) is False


def test_keep_when_wparam_zero() -> None:
    # wParam == 0 means Windows isn't asking us to compute the client rect.
    assert swallow_nccalcsize(True, _WM_NCCALCSIZE, wparam=0) is False


def test_on_top_flag_preserves_other_flags_and_visible_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import gui.frameless_win as frameless_win

    monkeypatch.setattr(frameless_win, "_IS_WIN", False)
    app = QApplication.instance() or QApplication([])
    window = FramelessWindow()
    window.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
    window.resize(320, 240)
    window.setWindowOpacity(0.75)
    window.show()
    app.processEvents()
    size = window.size()
    opacity = window.windowOpacity()
    flags = window.windowFlags()

    window.set_stays_on_top(True)
    app.processEvents()

    assert window.isVisible()
    assert window.size() == size
    assert window.windowOpacity() == opacity
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.windowFlags() & Qt.WindowType.WindowMinimizeButtonHint
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint == (
        flags & Qt.WindowType.FramelessWindowHint
    )
    window.set_frameless(True)
    assert window.is_on_top
    window.set_frameless(False)
    assert window.is_on_top
    window.close()
