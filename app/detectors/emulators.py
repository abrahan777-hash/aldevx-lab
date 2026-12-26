"""Detección automática de emuladores populares y escaneo de carpetas ROM."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from app.config_manager import available_drives
from app.logging_config import get_logger

logger = get_logger("detectors.emulators")

EMULATOR_EXE_HINTS: dict[str, list[str]] = {
    "pcsx2": ["pcsx2-qt.exe", "pcsx2.exe"],
    "rpcs3": ["rpcs3.exe"],
    "ppsspp": ["PPSSPPWindows64.exe", "PPSSPPWindows.exe"],
    "retroarch": ["retroarch.exe"],
    "dolphin": ["Dolphin.exe", "dolphin-emu.exe"],
}

COMMON_EMULATOR_DIRS = [
    "Emulators",
    "Emuladores",
    "Games/Emulators",
    "Program Files",
    "Program Files (x86)",
]


def auto_detect_emulators(emulators: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Busca ejecutables de emuladores configurados en rutas comunes de todos los discos."""
    search_bases: list[Path] = [
        Path.home() / "Emulators",
        Path.home() / "Emuladores",
        Path.home() / "Games" / "Emulators",
        Path.home() / "AppData" / "Roaming" / "RetroArch",
    ]
    for drive in available_drives():
        root = Path(drive)
        for rel in COMMON_EMULATOR_DIRS:
            cand = root / rel
            if cand.exists():
                search_bases.append(cand)

    # También revisar carpetas de emuladores en la raíz de C:/D:
    for drive in available_drives():
        root = Path(drive)
        for emu_id in EMULATOR_EXE_HINTS:
            cand = root / emu_id
            if cand.exists():
                search_bases.append(cand)

    updated: list[dict[str, Any]] = []
    for emu in emulators:
        emu_copy = dict(emu)
        current_exe = str(emu_copy.get("exe_path") or "")
        if current_exe and Path(current_exe).exists():
            updated.append(emu_copy)
            continue

        hints = [h.lower() for h in EMULATOR_EXE_HINTS.get(emu_copy["id"], [])]
        found_exe: str | None = None
        for base in search_bases:
            if found_exe:
                break
            try:
                for dirpath, dirs, files in os.walk(base):
                    rel_depth = len(Path(dirpath).relative_to(base).parts)
                    if rel_depth > 2:
                        dirs[:] = []
                        continue
                    for fname in files:
                        if fname.lower() in hints:
                            found_exe = str(Path(dirpath) / fname)
                            break
                    if found_exe:
                        break
            except (OSError, ValueError):
                continue

        if found_exe:
            emu_copy["exe_path"] = found_exe
            logger.info("Emulador detectado: %s -> %s", emu_copy["name"], found_exe)
        updated.append(emu_copy)
    return updated


def scan_roms_for_emulator(
    emu: dict[str, Any],
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Escanea las carpetas de ROM configuradas para un emulador específico."""
    found: list[dict[str, Any]] = []
    if not emu.get("enabled", True):
        return found

    extensions = {str(ext).lower() for ext in emu.get("extensions", []) if ext}
    if not extensions:
        return found

    seen: set[str] = set()
    for rom_dir_str in emu.get("rom_dirs", []):
        if cancel_check and cancel_check():
            break
        rom_dir = Path(rom_dir_str)
        if not rom_dir.exists():
            continue
        try:
            for dirpath, _dirs, files in os.walk(rom_dir):
                if cancel_check and cancel_check():
                    break
                for fname in files:
                    fpath = Path(dirpath) / fname
                    if fpath.suffix.lower() not in extensions:
                        continue
                    key = str(fpath).lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    found.append(
                        {
                            "name": fpath.stem.replace("_", " ").strip(),
                            "platform": "Emulador",
                            "launch_target": str(fpath),
                            "install_path": str(fpath.parent),
                            "cover_path": None,
                            "source": f"emulator:{emu['id']}",
                            "emulator_id": emu["id"],
                            "genre": emu.get("system") or None,
                            "is_installed": 1,
                        }
                    )
        except OSError as exc:
            logger.debug("Error escaneando ROMs en %s: %s", rom_dir, exc)
    return found


def detect(
    config: dict[str, Any],
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Escanea todas las carpetas ROM de los emuladores habilitados."""
    emulators = config.get("emulators", [])
    found: list[dict[str, Any]] = []
    for emu in emulators:
        if cancel_check and cancel_check():
            break
        if not emu.get("enabled", True) or not emu.get("rom_dirs"):
            continue
        if progress_cb:
            progress_cb(f"Emulador {emu['name']}: explorando carpetas de ROMs...")
        found.extend(scan_roms_for_emulator(emu, cancel_check))
    logger.info("Emuladores detector encontró %d ROM(s).", len(found))
    return found
