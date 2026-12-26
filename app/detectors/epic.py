"""Detector real de videojuegos instalados mediante Epic Games Launcher."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable

from app.logging_config import get_logger

logger = get_logger("detectors.epic")


def detect(
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Lee los manifiestos .item oficiales de Epic Games sin modificar archivos."""
    roots = [
        Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
        / "Epic"
        / "EpicGamesLauncher"
        / "Data"
        / "Manifests",
        Path.home() / "AppData" / "Local" / "EpicGamesLauncher" / "Saved" / "Config" / "Windows",
    ]
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    for root in roots:
        if cancel_check and cancel_check():
            break
        if not root.exists():
            continue
        if progress_cb:
            progress_cb(f"Epic Games: revisando {root}...")
        for item in root.glob("*.item"):
            if cancel_check and cancel_check():
                break
            try:
                data = json.loads(item.read_text(encoding="utf-8", errors="ignore"))
                name = str(data.get("DisplayName") or data.get("AppName") or "").strip()
                if not name:
                    continue
                location = str(data.get("InstallLocation") or "").strip()
                launch_exe = str(data.get("LaunchExecutable") or "").strip()
                namespace = str(data.get("CatalogNamespace") or "").strip()
                item_id = str(data.get("CatalogItemId") or "").strip()
                app_name = str(data.get("AppName") or "").strip()

                # Evita duplicados entre carpetas de manifiestos
                dedupe_key = (app_name or location or name).lower()
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)

                # Preferir URI oficial de Epic si están los identificadores completos
                if namespace and item_id and app_name:
                    target = (
                        f"com.epicgames.launcher://apps/{namespace}:{item_id}:{app_name}"
                        "?action=launch&silent=true"
                    )
                elif location and launch_exe:
                    target = str(Path(location) / launch_exe)
                elif location:
                    target = location
                else:
                    continue

                is_installed = 1 if (location and Path(location).exists()) else 0
                found.append(
                    {
                        "name": name,
                        "platform": "Epic Games",
                        "launch_target": target,
                        "install_path": location or None,
                        "cover_path": None,
                        "source": "epic",
                        "app_id": app_name or None,
                        "is_installed": is_installed,
                    }
                )
            except (OSError, ValueError, TypeError) as exc:
                logger.debug("Manifiesto Epic inválido %s: %s", item, exc)
                continue

    logger.info("Epic Games detector encontró %d juego(s).", len(found))
    return found
