"""Detectores reales para Ubisoft Connect, EA App, Battle.net, Rockstar Games y GOG Galaxy."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from app.logging_config import get_logger

logger = get_logger("detectors.other_launchers")


def _find_main_exe(folder: Path, hint: str = "") -> Path | None:
    if not folder.exists():
        return None
    bad = ("unins", "setup", "redist", "crash", "helper", "update", "launcher", "install")
    exes: list[Path] = []
    for sub in (folder, folder / "bin", folder / "Binaries" / "Win64", folder / "x64"):
        try:
            if not sub.exists():
                continue
            for f in sub.glob("*.exe"):
                if not any(b in f.name.lower() for b in bad):
                    exes.append(f)
        except OSError:
            continue
    if not exes:
        return None
    norm = "".join(c for c in (hint or folder.name).lower() if c.isalnum())
    exes.sort(
        key=lambda p: (
            1 if norm and norm[:5] in "".join(c for c in p.stem.lower() if c.isalnum()) else 0,
            p.stat().st_size if p.exists() else 0,
        ),
        reverse=True,
    )
    return exes[0]


def detect_ubisoft() -> list[dict[str, Any]]:
    """Detecta juegos instalados mediante Ubisoft Connect desde el registro de Windows."""
    if os.name != "nt":
        return []
    import winreg

    found: list[dict[str, Any]] = []
    key_path = r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
            count, _, _ = winreg.QueryInfoKey(root)
            for idx in range(count):
                game_id = winreg.EnumKey(root, idx)
                try:
                    with winreg.OpenKey(root, game_id) as gk:
                        install_dir, _ = winreg.QueryValueEx(gk, "InstallDir")
                        if not install_dir:
                            continue
                        p = Path(str(install_dir))
                        if not p.exists():
                            continue
                        found.append(
                            {
                                "name": p.name,
                                "platform": "Ubisoft Connect",
                                "launch_target": f"uplay://launch/{game_id}/0",
                                "install_path": str(p),
                                "source": "ubisoft",
                                "app_id": game_id,
                                "is_installed": 1,
                            }
                        )
                except OSError:
                    continue
    except OSError:
        pass
    return found


def detect_gog() -> list[dict[str, Any]]:
    """Detecta videojuegos instalados mediante GOG Galaxy desde el registro oficial."""
    if os.name != "nt":
        return []
    import winreg

    found: list[dict[str, Any]] = []
    for key_path in (r"SOFTWARE\WOW6432Node\GOG.com\Games", r"SOFTWARE\GOG.com\Games"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
                count, _, _ = winreg.QueryInfoKey(root)
                for idx in range(count):
                    game_id = winreg.EnumKey(root, idx)
                    try:
                        with winreg.OpenKey(root, game_id) as gk:
                            def _val(n: str) -> str:
                                try:
                                    v, _ = winreg.QueryValueEx(gk, n)
                                    return str(v or "").strip()
                                except OSError:
                                    return ""

                            name = _val("gameName")
                            path_str = _val("path")
                            exe = _val("exe")
                            if not name or not path_str:
                                continue
                            target = exe if (exe and Path(exe).exists()) else str(Path(path_str))
                            found.append(
                                {
                                    "name": name,
                                    "platform": "GOG Galaxy",
                                    "launch_target": target,
                                    "install_path": path_str,
                                    "source": "gog",
                                    "app_id": game_id,
                                    "is_installed": 1 if Path(path_str).exists() else 0,
                                }
                            )
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def detect_ea() -> list[dict[str, Any]]:
    """Detecta juegos instalados mediante EA App en el registro o carpetas EA Games."""
    if os.name != "nt":
        return []
    import winreg

    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for key_path in (r"SOFTWARE\Electronic Arts", r"SOFTWARE\WOW6432Node\Electronic Arts"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
                count, _, _ = winreg.QueryInfoKey(root)
                for idx in range(count):
                    sub = winreg.EnumKey(root, idx)
                    if sub.lower() in {"ea desktop", "ea core", "origin", "ea app"}:
                        continue
                    try:
                        with winreg.OpenKey(root, sub) as gk:
                            install_dir, _ = winreg.QueryValueEx(gk, "Install Dir")
                            p = Path(str(install_dir))
                            if not p.exists():
                                continue
                            exe = _find_main_exe(p, sub)
                            if not exe:
                                continue
                            k = str(p).lower()
                            if k in seen:
                                continue
                            seen.add(k)
                            found.append(
                                {
                                    "name": sub,
                                    "platform": "EA App",
                                    "launch_target": str(exe),
                                    "install_path": str(p),
                                    "source": "ea",
                                    "is_installed": 1,
                                }
                            )
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def detect_rockstar() -> list[dict[str, Any]]:
    """Detecta juegos de Rockstar Games Launcher desde el registro de Windows."""
    if os.name != "nt":
        return []
    import winreg

    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    key_path = r"SOFTWARE\WOW6432Node\Rockstar Games"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
            count, _, _ = winreg.QueryInfoKey(root)
            for idx in range(count):
                sub = winreg.EnumKey(root, idx)
                if sub.lower() in {"launcher", "social club", "rockstar games social club"}:
                    continue
                try:
                    with winreg.OpenKey(root, sub) as gk:
                        install_dir, _ = winreg.QueryValueEx(gk, "InstallFolder")
                        p = Path(str(install_dir))
                        if not p.exists():
                            continue
                        exe = _find_main_exe(p, sub)
                        if not exe:
                            continue
                        k = str(p).lower()
                        if k in seen:
                            continue
                        seen.add(k)
                        found.append(
                            {
                                "name": sub,
                                "platform": "Rockstar Games",
                                "launch_target": str(exe),
                                "install_path": str(p),
                                "source": "rockstar",
                                "is_installed": 1,
                            }
                        )
                except OSError:
                    continue
    except OSError:
        pass
    return found


def detect_battlenet() -> list[dict[str, Any]]:
    """Detecta juegos de Blizzard / Battle.net registrados en Uninstall."""
    if os.name != "nt":
        return []
    import winreg

    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    key_path = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
            count, _, _ = winreg.QueryInfoKey(root)
            for idx in range(count):
                sub = winreg.EnumKey(root, idx)
                try:
                    with winreg.OpenKey(root, sub) as gk:
                        def _val(n: str) -> str:
                            try:
                                v, _ = winreg.QueryValueEx(gk, n)
                                return str(v or "").strip()
                            except OSError:
                                return ""

                        pub = _val("Publisher")
                        name = _val("DisplayName")
                        loc = _val("InstallLocation")
                        if "blizzard" not in pub.lower() or not name or name.lower() == "battle.net":
                            continue
                        if not loc or not Path(loc).exists():
                            continue
                        exe = _find_main_exe(Path(loc), name)
                        if not exe:
                            continue
                        k = name.lower()
                        if k in seen:
                            continue
                        seen.add(k)
                        found.append(
                            {
                                "name": name,
                                "platform": "Battle.net",
                                "launch_target": str(exe),
                                "install_path": loc,
                                "source": "battlenet",
                                "is_installed": 1,
                            }
                        )
                except OSError:
                    continue
    except OSError:
        pass
    return found


def detect(
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Ejecuta todos los detectores adicionales de launchers oficiales de PC."""
    results: list[dict[str, Any]] = []
    providers = [
        ("Ubisoft Connect", detect_ubisoft),
        ("EA App", detect_ea),
        ("Battle.net", detect_battlenet),
        ("Rockstar Games", detect_rockstar),
        ("GOG Galaxy", detect_gog),
    ]
    for label, fn in providers:
        if cancel_check and cancel_check():
            break
        if progress_cb:
            progress_cb(f"{label}: buscando videojuegos instalados...")
        try:
            results.extend(fn())
        except Exception as exc:
            logger.debug("Error en detector %s: %s", label, exc)
    logger.info("Otros launchers detectaron %d videojuego(s).", len(results))
    return results
