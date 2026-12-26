"""Detector conservador de juegos de Xbox / Microsoft Store en Windows."""

from __future__ import annotations

import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable

from app.config_manager import available_drives
from app.logging_config import get_logger

logger = get_logger("detectors.xbox")

# Solo incluimos carpetas XboxGames conocidas y paquetes con contenido de juego válido.
SKIP_NAMES = (
    "xbox identity provider",
    "gaming services",
    "xbox app",
    "xbox game bar",
    "game bar",
    "microsoft store",
    "xbox tcui",
    "xbox speech",
    "xbox live",
)


def _detect_xbox_folders(
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    for drive in available_drives():
        if cancel_check and cancel_check():
            break
        xbox_root = Path(drive) / "XboxGames"
        if not xbox_root.exists():
            continue
        try:
            for game_dir in xbox_root.iterdir():
                if cancel_check and cancel_check():
                    break
                if not game_dir.is_dir():
                    continue
                content_dir = game_dir / "Content"
                if not content_dir.exists():
                    continue
                name = game_dir.name.strip()
                if not name or any(s in name.lower() for s in SKIP_NAMES):
                    continue

                # Intentar leer MicrosoftGame.config si existe
                config_file = content_dir / "MicrosoftGame.config"
                exe_target: Path | None = None
                if config_file.exists():
                    try:
                        tree = ET.parse(config_file)
                        root = tree.getroot()
                        for elem in root.iter():
                            tag = elem.tag.split("}")[-1].lower()
                            if tag == "shellvisuals":
                                display = elem.attrib.get("DefaultDisplayName")
                                if display and not display.startswith("ms-resource:"):
                                    name = display.strip()
                            elif tag == "executable" and not exe_target:
                                exe_name = elem.attrib.get("Name")
                                if exe_name:
                                    candidate = content_dir / exe_name
                                    if candidate.exists():
                                        exe_target = candidate
                    except ET.ParseError:
                        pass

                if not exe_target:
                    # Buscar ejecutable principal (excluyendo utilidades)
                    exes = [
                        p
                        for p in content_dir.glob("*.exe")
                        if not any(
                            bad in p.name.lower()
                            for bad in ("gamelaunchhelper", "unins", "crash", "setup", "redist")
                        )
                    ]
                    if exes:
                        exe_target = exes[0]

                if not exe_target:
                    continue

                key = str(exe_target).lower()
                if key in seen:
                    continue
                seen.add(key)
                found.append(
                    {
                        "name": name,
                        "platform": "Xbox / Microsoft Store",
                        "launch_target": str(exe_target),
                        "install_path": str(content_dir),
                        "cover_path": None,
                        "source": "xbox",
                        "is_installed": 1,
                    }
                )
        except OSError as exc:
            logger.debug("No se pudo leer %s: %s", xbox_root, exc)

    return found


def _detect_appx_games() -> list[dict[str, Any]]:
    """Consulta opcional de paquetes Appx con permisos de juego en Windows."""
    if os.name != "nt":
        return []
    ps_script = (
        "Get-AppxPackage | Where-Object { "
        "$_.IsFramework -eq $false -and $_.InstallLocation -like '*XboxGames*' "
        "} | Select-Object Name, PackageFamilyName, InstallLocation | ConvertTo-Json -Compress"
    )
    found: list[dict[str, Any]] = []
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw = proc.stdout.strip()
        if not raw:
            return []
        data = json.loads(raw)
        items = data if isinstance(data, list) else [data]
        for item in items:
            family = item.get("PackageFamilyName")
            install_loc = item.get("InstallLocation")
            name = item.get("Name") or ""
            if not family or not name or any(s in name.lower() for s in SKIP_NAMES):
                continue
            pretty = name.split(".")[-1]
            found.append(
                {
                    "name": pretty,
                    "platform": "Xbox / Microsoft Store",
                    "launch_target": f"shell:AppsFolder\\{family}!App",
                    "install_path": install_loc,
                    "cover_path": None,
                    "source": "xbox_appx",
                    "is_installed": 1,
                }
            )
    except Exception as exc:
        logger.debug("Consulta Appx Xbox omitida: %s", exc)
    return found


def detect(
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    if progress_cb:
        progress_cb("Xbox / Microsoft Store: buscando juegos instalados...")
    found = _detect_xbox_folders(cancel_check)
    if not (cancel_check and cancel_check()):
        seen_paths = {(g.get("install_path") or "").lower() for g in found if g.get("install_path")}
        for item in _detect_appx_games():
            if (item.get("install_path") or "").lower() in seen_paths:
                continue
            found.append(item)
    logger.info("Xbox detector encontró %d juego(s).", len(found))
    return found
