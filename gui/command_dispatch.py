"""Route preference and appearance commands to MainWindow collaborators."""

from __future__ import annotations

from typing import TYPE_CHECKING

from gui.commands import WINDOW_BARS_COMMAND, WINDOW_ON_TOP_COMMAND
from gui.syntax import CATEGORIES

if TYPE_CHECKING:
    from gui.main_window import MainWindow


def dispatch_window_command(window: MainWindow, name: str) -> bool:
    if name.startswith("/window-opacity"):
        window._chrome.set_opacity(name.partition(" ")[2].strip())
    elif name == WINDOW_ON_TOP_COMMAND or name.startswith(f"{WINDOW_ON_TOP_COMMAND} "):
        window._chrome.set_on_top(name.partition(" ")[2])
    elif name == "/window-title":
        window._chrome.toggle_title()
    else:
        return False
    return True


def dispatch_appearance_command(window: MainWindow, name: str) -> bool:
    if name.startswith("/window-background-color"):
        window._appearance.set_color("window/bg_color", name.partition(" ")[2].strip())
    elif name.startswith("/window-font-color"):
        window._appearance.set_color("window/font_color", name.partition(" ")[2].strip())
    elif name.startswith("/window-theme"):
        window._appearance.set_theme(name.partition(" ")[2].strip())
    elif name.startswith("/window-highlighting"):
        window._appearance.set_highlighting(name.partition(" ")[2].strip())
    else:
        return False
    return True


def dispatch_editor_command(window: MainWindow, name: str) -> bool:
    if name == WINDOW_BARS_COMMAND or name.startswith(f"{WINDOW_BARS_COMMAND} "):
        window._prefs.set_bars(name.partition(" ")[2])
    elif name.startswith("/window-margin"):
        window._prefs.set_margin(name.partition(" ")[2].strip())
    elif name.startswith("/round"):
        window._prefs.set_round(name.partition(" ")[2].strip())
    else:
        return False
    return True


def dispatch_syntax_command(window: MainWindow, name: str) -> bool:
    if name.startswith("/currency-rates"):
        window._currency.set_download(name.partition(" ")[2].strip())
        return True
    for category in CATEGORIES:
        if name.startswith(f"/window-{category}-color"):
            window._appearance.set_syntax_color(category, name.partition(" ")[2].strip())
            return True
    return False
