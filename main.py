"""Punto de entrada principal de ALDEVX GAMEVERSE."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.logging_config import get_logger, setup_logging
from app.ui import GameHubWindow

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
APP_ICON_ICO = ASSETS_DIR / "aldevx_gameverse.ico"
APP_ICON_PNG = ASSETS_DIR / "aldevx_gameverse.png"


def _install_excepthook(logger) -> None:
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical("Excepción no controlada", exc_info=(exc_type, exc_value, exc_traceback))

    sys.excepthook = handle_exception


def main() -> None:
    setup_logging()
    logger = get_logger("main")
    _install_excepthook(logger)

    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "ALDEVX.Gameverse.Launcher"
            )
        except Exception:
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("ALDEVX GAMEVERSE")
    app.setOrganizationName("ALDEVX")

    icon_path = APP_ICON_ICO if APP_ICON_ICO.exists() else APP_ICON_PNG
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    logger.info("Iniciando ALDEVX GAMEVERSE...")
    window = GameHubWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
