"""Application entry point: launch the Numi-style calculator window.

Supports the automation-demo contract via the optional
automated-screenshot-connector library: ``--automation-demo <id>`` plays a
scripted, recordable demo and exits. A normal start does not need the library.
"""

from __future__ import annotations

import sys
from pathlib import Path

from app_logger import AppLogger

_ICON = Path(__file__).resolve().parent / "assets" / "icon.png"


def main() -> int:
    from PySide6.QtCore import QLocale
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from gui import i18n
    from gui.main_window import MainWindow

    logger = AppLogger.get(__name__)
    options = None
    if sys.argv[1:]:  # every supported argument belongs to the demo contract
        try:
            from demo import playback
        except ModuleNotFoundError as error:
            if error.name != "automated_screenshot_connector":
                raise
            logger.error("command-line arguments need the automated-screenshot-connector package")
            return 2
        options = playback.parse_options(sys.argv[1:])
        if options is None:
            return 2

    logger.info("starting calculator")
    app = QApplication(sys.argv)
    app.setOrganizationName("BenjaminKobjolke")
    if _ICON.exists():
        app.setWindowIcon(QIcon(str(_ICON)))
    # Demo runs pin the UI language per recording; otherwise follow the OS
    language = QLocale.system().name().split("_")[0]
    if options is not None:
        playback.prepare_settings(options)
        language = options.demo_language or language
    else:
        app.setApplicationName("FastCalculator")
    i18n.set_language(language)
    window = MainWindow()

    if options is not None:
        _player = playback.start(window, options)  # reference keeps it alive during exec()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
