"""Análisis y limpieza segura de residuos tras desinstalar un videojuego."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.logging_config import get_logger

logger = get_logger("cleanup_manager")

# Directorios estrictamente protegidos: JAMÁS se permite borrar nada dentro ni iguales a estos.
PROTECTED_DIR_NAMES = {
    "windows",
    "system32",
    "syswow64",
    "program files",
    "program files (x86)",
    "programdata",
    "users",
    "steam",
    "steamapps",
    "steamlibrary",
    "common",
    "epic games",
    "xboxgames",
    "windowsapps",
    "bluestacks_nxt",
    "bluestacks_bgp64",
    "bluestacks x",
    "engine",
    "userdata",
    "desktop",
    "documents",
    "downloads",
}

SAVE_DIR_KEYWORDS = ("save", "saves", "saved", "savedata", "savegame", "profile", "profiles")


@dataclass
class CleanupCandidate:
    """Archivo o carpeta candidata a limpieza verificada."""

    path: str
    size_bytes: int
    category: str  # "cache" | "logs" | "install_remnant" | "savegame"
    is_savegame: bool = False
    selected_by_default: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "size_bytes": self.size_bytes,
            "category": self.category,
            "is_savegame": self.is_savegame,
            "selected_by_default": self.selected_by_default,
        }


def format_size(num_bytes: int) -> str:
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{num_bytes} B"


def directory_size(path: Path, max_files: int = 8000) -> int:
    """Calcula el tamaño aproximado de una ruta sin bloquear en carpetas enormes."""
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    count = 0
    try:
        for dirpath, _dirs, files in os.walk(path):
            for fname in files:
                count += 1
                if count > max_files:
                    return total
                try:
                    total += (Path(dirpath) / fname).stat().st_size
                except OSError:
                    continue
    except OSError:
        pass
    return total


def is_protected_path(path: Path) -> bool:
    """Evita borrar raíces de disco, carpetas del sistema o directorios compartidos."""
    try:
        resolved = path.resolve()
    except OSError:
        return True

    # Raíz de disco (C:\, D:\)
    if resolved == resolved.anchor or len(resolved.parts) <= 2:
        return True

    # Exactamente una carpeta protegida (p. ej. D:\SteamLibrary\steamapps\common)
    if resolved.name.lower() in PROTECTED_DIR_NAMES:
        return True

    # Nunca tocar nada dentro de Windows o System32
    parts_low = [p.lower() for p in resolved.parts]
    if "windows" in parts_low and ("system32" in parts_low or "syswow64" in parts_low):
        return True
    if "bluestacks_nxt" in parts_low or "bluestacks x" in parts_low:
        return True
    return False


def analyze_residuals(game: dict[str, Any]) -> list[CleanupCandidate]:
    """Busca únicamente residuos seguros y explícitamente asociados a la ruta del juego."""
    platform = str(game.get("platform") or "")
    if platform == "BlueStacks / Android":
        # Para juegos Android solo se limpia mediante ADB uninstall (nunca tocamos Engine/).
        return []

    candidates: list[CleanupCandidate] = []
    install_raw = str(game.get("install_path") or "").strip()
    if not install_raw:
        return []

    install_dir = Path(install_raw)
    if not install_dir.exists() or is_protected_path(install_dir):
        return []

    # 1. Subcarpetas internas comunes de caché/logs del propio juego
    try:
        for child in install_dir.iterdir():
            if not child.is_dir():
                continue
            name_low = child.name.lower()
            if name_low in {"logs", "log", "cache", "shadercache", "crashreports", "crashes", "temp"}:
                sz = directory_size(child)
                if sz > 0:
                    candidates.append(
                        CleanupCandidate(
                            path=str(child),
                            size_bytes=sz,
                            category="cache" if "cache" in name_low else "logs",
                            is_savegame=False,
                            selected_by_default=False,
                        )
                    )
            elif any(k in name_low for k in SAVE_DIR_KEYWORDS):
                sz = directory_size(child)
                if sz > 0:
                    candidates.append(
                        CleanupCandidate(
                            path=str(child),
                            size_bytes=sz,
                            category="savegame",
                            is_savegame=True,
                            selected_by_default=False,
                        )
                    )
    except OSError as exc:
        logger.debug("Error inspeccionando residuos en %s: %s", install_dir, exc)

    return candidates


def delete_verified_paths(paths: list[str]) -> dict[str, Any]:
    """Elimina únicamente las rutas explícitamente aprobadas que no estén protegidas."""
    deleted: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []
    freed_bytes = 0

    for raw in paths:
        p = Path(raw)
        if not p.exists():
            skipped.append(raw)
            continue
        if is_protected_path(p):
            logger.warning("Limpieza bloqueada por protección de seguridad: %s", p)
            skipped.append(f"{raw} (protegida)")
            continue
        try:
            sz = directory_size(p)
            if p.is_file() or p.is_symlink():
                p.unlink()
            else:
                shutil.rmtree(p)
            deleted.append(raw)
            freed_bytes += sz
            logger.info("Residuo eliminado con autorización: %s (%s)", p, format_size(sz))
        except OSError as exc:
            errors.append(f"{raw}: {exc}")
            logger.error("Error eliminando residuo %s: %s", p, exc)

    return {
        "deleted": deleted,
        "skipped": skipped,
        "errors": errors,
        "freed_bytes": freed_bytes,
    }
