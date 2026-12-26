"""Configuración centralizada del sistema de registros (logs) de ALDEVX GAME HUB."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
LOGS_DIR = DATA_DIR / "logs"
LOG_FILE = LOGS_DIR / "aldevx_game_hub.log"

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configura el logger raíz de la aplicación con rotación de archivos."""
    global _CONFIGURED
    logger = logging.getLogger("aldevx")
    if _CONFIGURED:
        return logger

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(level)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.WARNING)
    logger.addHandler(console_handler)

    _CONFIGURED = True
    logger.info("Sistema de logs inicializado en %s", LOG_FILE)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Obtiene un logger hijo bajo el espacio de nombres aldevx."""
    setup_logging()
    return logging.getLogger(f"aldevx.{name}")
