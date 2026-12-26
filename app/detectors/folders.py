"""Escáner inteligente de carpetas de juegos independientes en múltiples discos."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from app.config_manager import available_drives
from app.logging_config import get_logger

logger = get_logger("detectors.folders")

BAD_EXE_SUBSTRINGS = (
    "unins",
    "setup",
    "install",
    "redist",
    "vc_redist",
    "vcredist",
    "dxsetup",
    "dotnet",
    "directx",
    "crashreport",
    "crashhandler",
    "bugreport",
    "updater",
    "update",
    "patcher",
    "helper",
    "service",
    "daemon",
    "server",
    "python",
    "pip",
    "node",
    "npm",
    "git",
    "ffmpeg",
    "ffprobe",
    "7z",
    "winrar",
    "cefsharp",
    "unitycrashhandler",
    "unrealcefsubprocess",
    "epicwebhelper",
    "easyanticheat",
    "battleye",
    "beservice",
    "benchmark",
    "config",
    "settings",
    "editor",
    "launcher",
)

GOOD_EXE_SUBSTRINGS = ("shipping", "win64", "game", "client", "play")

COMMON_GAME_SUBDIRS = (
    "Games",
    "Juegos",
    "SteamLibrary/steamapps/common",
    "Epic Games",
    "GOG Games",
    "Riot Games",
)


def _candidate_roots(config: dict[str, Any]) -> list[Path]:
    raw_drives = config.get("scan_drives")
    selected_drives = available_drives() if raw_drives is None else raw_drives
    roots: list[Path] = []

    for drive_str in selected_drives:
        drive = Path(drive_str)
        if not drive.exists():
            continue
        for subdir in COMMON_GAME_SUBDIRS:
            cand = drive / subdir
            if cand.exists():
                roots.append(cand)

    for custom in config.get("scan_roots", []):
        if custom:
            cand = Path(custom)
            if cand.exists():
                roots.append(cand)

    if config.get("scan_common_folders", True):
        for home_sub in ("Games", "Juegos"):
            cand = Path.home() / home_sub
            if cand.exists():
                roots.append(cand)

    unique: dict[str, Path] = {}
    for p in roots:
        unique[str(p).lower()] = p
    return list(unique.values())


def _is_playable_exe(path: Path) -> bool:
    name_low = path.name.lower()
    if not name_low.endswith(".exe"):
        return False
    if any(bad in name_low for bad in BAD_EXE_SUBSTRINGS):
        return False
    try:
        # Evitar stubs/utilidades diminutas (< 250 KB)
        if path.stat().st_size < 250 * 1024:
            return False
    except OSError:
        return False
    return True


def _pick_best_exe(folder: Path, files: list[str]) -> Path | None:
    playable: list[Path] = []
    for fname in files:
        fpath = folder / fname
        if _is_playable_exe(fpath):
            playable.append(fpath)
    if not playable:
        return None

    folder_norm = folder.name.lower().replace(" ", "").replace("-", "").replace("_", "")

    def score(p: Path) -> tuple[int, int]:
        stem_low = p.stem.lower()
        stem_norm = stem_low.replace(" ", "").replace("-", "").replace("_", "")
        pts = 0
        if stem_norm and (stem_norm in folder_norm or folder_norm in stem_norm):
            pts += 10
        if any(g in stem_low for g in GOOD_EXE_SUBSTRINGS):
            pts += 5
        try:
            size_mb = p.stat().st_size // (1024 * 1024)
        except OSError:
            size_mb = 0
        return (pts, size_mb)

    playable.sort(key=score, reverse=True)
    return playable[0]


def detect(
    config: dict[str, Any],
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Explora carpetas seleccionadas evitando falsos positivos y duplicados."""
    found: list[dict[str, Any]] = []
    seen_dirs: set[str] = set()
    excluded = {x.lower() for x in config.get("exclude_dir_names", [])}
    max_depth = int(config.get("max_scan_depth", 4))

    roots = _candidate_roots(config)
    for root in roots:
        if cancel_check and cancel_check():
            break
        if progress_cb:
            progress_cb(f"Carpetas: analizando {root}...")
        try:
            for current, dirs, files in os.walk(root):
                if cancel_check and cancel_check():
                    break
                current_path = Path(current)
                try:
                    depth = len(current_path.relative_to(root).parts)
                except ValueError:
                    depth = 0
                dirs[:] = [
                    d
                    for d in dirs
                    if d.lower() not in excluded and not d.startswith(".") and depth < max_depth
                ]
                # No tratar la raíz general (p. ej. D:\Games) como un juego
                if depth == 0:
                    continue
                chosen = _pick_best_exe(current_path, files)
                if not chosen:
                    continue

                # Determinar nombre limpio (si estamos dentro de Binaries/Win64 subir al nombre real)
                display_dir = current_path
                for _ in range(3):
                    if display_dir.name.lower() in {"win64", "win32", "binaries", "bin", "x64", "x86", "release"}:
                        if display_dir.parent != root:
                            display_dir = display_dir.parent
                    else:
                        break

                dir_key = str(display_dir).lower()
                if dir_key in seen_dirs:
                    continue
                seen_dirs.add(dir_key)

                found.append(
                    {
                        "name": display_dir.name,
                        "platform": "PC / Detectado",
                        "launch_target": str(chosen),
                        "install_path": str(display_dir),
                        "cover_path": None,
                        "source": "folder_scan",
                        "is_installed": 1,
                    }
                )
        except (OSError, ValueError) as exc:
            logger.debug("Error escaneando %s: %s", root, exc)
            continue

    logger.info("Folders detector encontró %d posible(s) juego(s).", len(found))
    return found
