"""Runs a demo script in the calculator window.

Needs the optional automated-screenshot-connector package, so ``main`` imports
this module only when command-line arguments ask for a demo.
"""

from __future__ import annotations

from collections.abc import Sequence

from automated_screenshot_connector import (
    DemoClient,
    DemoOptions,
    localize_script,
    parse_demo_args,
)
from automated_screenshot_connector.qt import DemoPlayer, prepare_demo_settings
from PySide6.QtCore import Qt

from app_logger import AppLogger
from demo.scripts import DEMOS
from gui.main_window import MainWindow


def parse_options(argv: Sequence[str]) -> DemoOptions | None:
    """Parse the demo arguments; log the problem and return None when invalid."""
    logger = AppLogger.get(__name__)
    options, leftover = parse_demo_args(argv)
    if leftover:
        logger.error("unrecognized arguments: %s", " ".join(leftover))
        return None
    if options.demo not in DEMOS:
        logger.error("unknown demo id %s (available: %s)", options.demo, sorted(DEMOS))
        return None
    return options


def prepare_settings(options: DemoOptions) -> None:
    # Wiped temp-INI namespace: deterministic demo state, user's real
    # settings untouched. Our --automation-demo-set dialect: QSettings keys.
    prepare_demo_settings("FastCalculator-Demo", options.demo_settings)


def start(window: MainWindow, options: DemoOptions) -> DemoPlayer:
    """Show the window and play the demo; the caller keeps the player alive."""
    assert options.demo is not None  # parse_options accepts only known demo ids
    if options.demo_width is not None and options.demo_height is not None:
        window.resize(options.demo_width, options.demo_height)
    # No scrollbars in recordings: demo content is sized to fit the window, and
    # a scrollbar would show as a stray vertical line in the capture.
    for pane in (window._input, window._results):
        pane.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pane.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    script = localize_script(DEMOS[options.demo], dict(options.demo_texts))
    client = DemoClient(options.demo_port)
    window.show()
    # winId() is the native HWND, valid once the window is shown
    player = DemoPlayer(window._input, client, script, hwnd=int(window.winId()))
    player.start()
    return player
