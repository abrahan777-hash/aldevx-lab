"""Gestión persistente de configuración de ALDEVX GAME HUB."""

from __future__ import annotations

import json
import os
import string
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.logging_config import get_logger

logger = get_logger("config")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.json"
DEFAULT_IMAGES_DIR = PROJECT_ROOT / "data" / "cache"

DEFAULT_EMULATORS: list[dict[str, Any]] = [
    {
        "id": "pcsx2",
        "name": "PCSX2",
        "system": "PlayStation 2",
        "exe_path": "",
        "rom_dirs": [],
        "extensions": [".iso", ".chd", ".cso", ".bin", ".gz"],
        "args_template": '"{rom}"',
        "enabled": True,
    },
    {
        "id": "rpcs3",
        "name": "RPCS3",
        "system": "PlayStation 3",
        "exe_path": "",
        "rom_dirs": [],
        "extensions": [".iso", ".bin", ".eboot"],
        "args_template": '"{rom}"',
        "enabled": True,
    },
    {
        "id": "ppsspp",
        "name": "PPSSPP",
        "system": "PSP",
        "exe_path": "",
        "rom_dirs": [],
        "extensions": [".iso", ".cso", ".pbp"],
        "args_template": '"{rom}"',
        "enabled": True,
    },
    {
        "id": "retroarch",
        "name": "RetroArch",
        "system": "Multi-sistema",
        "exe_path": "",
        "rom_dirs": [],
        "extensions": [".sfc", ".smc", ".nes", ".gba", ".gbc", ".gb", ".n64", ".z64", ".md", ".cue", ".chd", ".iso", ".zip"],
        "args_template": '"{rom}"',
        "enabled": True,
    },
    {
        "id": "dolphin",
        "name": "Dolphin",
        "system": "GameCube / Wii",
        "exe_path": "",
        "rom_dirs": [],
        "extensions": [".iso", ".rvz", ".gcm", ".wbfs", ".wad"],
        "args_template": '-b -e "{rom}"',
        "enabled": True,
    },
]

DEFAULT_CONFIG: dict[str, Any] = {
    "scan_roots": [],
    "portable_app_dirs": [],
    "scan_drives": None,
    "scan_common_folders": True,
    "include_exe_names": ["game", "launcher", "start"],
    "exclude_dir_names": [
        "windows",
        "program files",
        "program files (x86)",
        "$recycle.bin",
        "system volume information",
        "windowsapps",
        "node_modules",
        ".git",
        "__pycache__",
        "appdata",
        "recovery",
        "perflogs",
        "msocache",
        "programdata",
        "drivers",
        "temp",
        "tmp",
        "cache",
    ],
    "max_scan_depth": 4,
    "detectors": {
        "steam": True,
        "epic": True,
        "xbox": True,
        "other_launchers": True,
        "bluestacks": True,
        "folders": True,
        "emulators": True,
    },
    "bluestacks": {
        "install_dir": "",
        "data_dir": "",
        "include_non_game_android_apps": False,
        "launch_wait_seconds": 15,
    },
    "theme": "cian_neon",
    "images_dir": str(DEFAULT_IMAGES_DIR),
    "fetch_online_metadata": True,
    "minimize_on_launch": False,
    "confirm_before_delete": True,
    "show_hidden_games": False,
    "emulators": DEFAULT_EMULATORS,
}


def available_drives() -> list[str]:
    """Devuelve la lista de letras de disco disponibles en Windows (p. ej. ['C:\\', 'D:\\'])."""
    drives: list[str] = []
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if Path(drive).exists():
                drives.append(drive)
    else:
        drives.append("/")
    return drives


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Carga la configuración desde config.json combinando con valores por defecto."""
    cfg_path = path or CONFIG_PATH
    if not cfg_path.exists():
        cfg = deepcopy(DEFAULT_CONFIG)
        save_config(cfg, cfg_path)
        return cfg
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("El archivo config.json no contiene un objeto JSON válido.")
        cfg = _deep_merge(DEFAULT_CONFIG, raw)
    except Exception as exc:
        logger.warning("Error leyendo config.json (%s). Se usarán valores por defecto.", exc)
        cfg = deepcopy(DEFAULT_CONFIG)
    return cfg


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    """Guarda la configuración en disco en formato UTF-8 legible."""
    cfg_path = path or CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Configuración guardada en %s", cfg_path)


def get_images_dir(config: dict[str, Any] | None = None) -> Path:
    """Obtiene y crea el directorio configurado para la caché de imágenes."""
    cfg = config if config is not None else load_config()
    raw_dir = cfg.get("images_dir") or str(DEFAULT_IMAGES_DIR)
    images_dir = Path(raw_dir)
    (images_dir / "covers").mkdir(parents=True, exist_ok=True)
    (images_dir / "heroes").mkdir(parents=True, exist_ok=True)
    return images_dir
