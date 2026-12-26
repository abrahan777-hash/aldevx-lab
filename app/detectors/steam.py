"""Detector real de bibliotecas y videojuegos instalados en Steam."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Callable

from app.logging_config import get_logger
from app.metadata import find_steam_local_art

logger = get_logger("detectors.steam")

SKIP_APP_NAMES = (
    "steamworks common redistributables",
    "steam linux runtime",
    "proton ",
    "steamvr",
)


def _registry_steam_paths() -> list[Path]:
    paths: list[Path] = []
    if os.name != "nt":
        return paths
    try:
        import winreg

        locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ]
        for hive, subkey, value_name in locations:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    val, _ = winreg.QueryValueEx(key, value_name)
                    if val:
                        paths.append(Path(str(val)))
            except OSError:
                continue
    except Exception:
        pass
    return paths


def _steam_roots() -> list[Path]:
    candidates = [
        *_registry_steam_paths(),
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Steam",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Steam",
        Path.home() / "Games" / "Steam",
    ]
    unique: dict[str, Path] = {}
    for base in candidates:
        if (base / "steamapps").exists():
            unique[str(base.resolve()).lower()] = base
    return list(unique.values())


def _library_paths(steam_root: Path) -> list[Path]:
    paths: dict[str, Path] = {}
    default_apps = steam_root / "steamapps"
    paths[str(default_apps).lower()] = default_apps

    vdf = default_apps / "libraryfolders.vdf"
    if vdf.exists():
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
            for raw in re.findall(r'"path"\s+"([^"]+)"', text):
                p = Path(raw.replace("\\\\", "\\")) / "steamapps"
                if p.exists():
                    paths[str(p).lower()] = p
        except OSError as exc:
            logger.debug("No se pudo leer libraryfolders.vdf: %s", exc)
    return list(paths.values())


def detect(
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Explora las bibliotecas de Steam instaladas y devuelve metadatos reales."""
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    roots = _steam_roots()
    if progress_cb:
        progress_cb(f"Steam: {len(roots)} instalación(es) encontrada(s).")

    for root in roots:
        if cancel_check and cancel_check():
            break
        for steamapps in _library_paths(root):
            if cancel_check and cancel_check():
                break
            if not steamapps.exists():
                continue
            for manifest in steamapps.glob("appmanifest_*.acf"):
                if cancel_check and cancel_check():
                    break
                try:
                    text = manifest.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                name_match = re.search(r'"name"\s+"([^"]+)"', text)
                install_match = re.search(r'"installdir"\s+"([^"]+)"', text)
                appid_match = re.search(r'"appid"\s+"(\d+)"', text)
                if not name_match or not install_match:
                    continue

                name = name_match.group(1).strip()
                if any(skip in name.lower() for skip in SKIP_APP_NAMES):
                    continue

                app_id = appid_match.group(1) if appid_match else manifest.stem.split("_")[-1]
                folder = steamapps / "common" / install_match.group(1)
                key = f"steam_{app_id}"
                if key in seen:
                    continue
                seen.add(key)

                cover_path, hero_path = find_steam_local_art(root, app_id)
                found.append(
                    {
                        "name": name,
                        "platform": "Steam",
                        "launch_target": f"steam://rungameid/{app_id}",
                        "install_path": str(folder),
                        "cover_path": cover_path,
                        "hero_path": hero_path,
                        "source": "steam",
                        "app_id": app_id,
                        "is_installed": 1 if folder.exists() else 0,
                    }
                )
    logger.info("Steam detector encontró %d juego(s).", len(found))
    return found
