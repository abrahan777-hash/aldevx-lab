"""Sistema de lanzamiento seguro y multiplataforma de ALDEVX GAME HUB."""

from __future__ import annotations

import os
import shlex
import subprocess
import webbrowser
from pathlib import Path
from typing import Any

from app.config_manager import load_config
from app.logging_config import get_logger

logger = get_logger("launcher")

URI_PREFIXES = (
    "steam://",
    "com.epicgames.launcher://",
    "uplay://",
    "shell:AppsFolder\\",
    "ms-xbox-app://",
)


class LaunchError(RuntimeError):
    """Error controlado y comprensible al iniciar un videojuego."""


def _find_emulator(emulator_id: str | None, config: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if not emulator_id:
        return None
    cfg = config if config is not None else load_config()
    for emu in cfg.get("emulators", []):
        if emu.get("id") == emulator_id:
            return emu
    return None


def launch_game(game: dict[str, Any], config: dict[str, Any] | None = None) -> None:
    """Inicia un videojuego respetando su plataforma, ejecutable y argumentos."""
    target = str(game.get("launch_target") or "").strip()
    name = str(game.get("name") or "Videojuego")
    platform = str(game.get("platform") or "")
    extra_args = str(game.get("launch_args") or "").strip()
    emulator_id = game.get("emulator_id")

    if not target:
        raise LaunchError(f"'{name}' no tiene una ruta o enlace de lanzamiento configurado.")

    # 0. Juego Android en BlueStacks 10
    if target.lower().startswith("bluestacks://") or platform == "BlueStacks / Android":
        from app.android_app_manager import AndroidAppManager
        from app.bluestacks_detector import detect_installation

        inst_id = str(game.get("instance_name") or "Pie64")
        pkg = str(game.get("package_name") or game.get("app_id") or "")
        if target.lower().startswith("bluestacks://"):
            rest = target.split("://", 1)[1]
            if "/" in rest:
                inst_part, pkg_part = rest.split("/", 1)
                if inst_part:
                    inst_id = inst_part
                if pkg_part:
                    pkg = pkg_part
        if not pkg:
            raise LaunchError(f"No se encontró el identificador de paquete Android de '{name}'.")
        bs = detect_installation(config)
        if not bs.is_installed:
            raise LaunchError(
                "No se encontró BlueStacks 10 instalado en este equipo."
            )
        mgr = AndroidAppManager(bs)
        wait_s = int(((config or {}).get("bluestacks") or {}).get("launch_wait_seconds", 15))
        try:
            mgr.launch_android_app(inst_id, pkg, wait_seconds=wait_s)
            return
        except Exception as exc:
            raise LaunchError(f"No se pudo iniciar '{name}' en BlueStacks 10: {exc}") from exc

    # 1. Juego de emulador (asociado a ROM + emulador)
    if emulator_id or (platform == "Emulador" and not target.lower().endswith(".exe")):
        emu = _find_emulator(emulator_id, config)
        if not emu:
            raise LaunchError(
                f"No se encontró la configuración del emulador para '{name}'. "
                "Configúralo en la sección Configuración → Emuladores."
            )
        emu_exe = Path(str(emu.get("exe_path") or ""))
        if not emu_exe.exists():
            raise LaunchError(
                f"No se encontró el ejecutable del emulador {emu.get('name')}: {emu_exe}"
            )
        rom_path = Path(target)
        if not rom_path.exists():
            raise LaunchError(f"No se encontró la ROM de '{name}': {rom_path}")

        template = str(emu.get("args_template") or '"{rom}"')
        cmd_str = template.replace("{rom}", str(rom_path))
        if extra_args:
            cmd_str = f"{cmd_str} {extra_args}".strip()
        cmd_args = shlex.split(cmd_str, posix=False)
        try:
            logger.info("Lanzando emulador %s con ROM %s", emu_exe, rom_path)
            subprocess.Popen([str(emu_exe), *cmd_args], cwd=str(emu_exe.parent))
            return
        except OSError as exc:
            raise LaunchError(f"No se pudo abrir {emu.get('name')}: {exc}") from exc

    # 2. Enlace URI oficial de plataforma (Steam, Epic, Xbox/MS Store)
    if target.lower().startswith(tuple(p.lower() for p in URI_PREFIXES)):
        try:
            logger.info("Abriendo URI de plataforma para '%s': %s", name, target)
            if target.lower().startswith("shell:appsfolder\\"):
                subprocess.Popen(["explorer.exe", target])
            else:
                webbrowser.open(target)
            return
        except Exception as exc:
            raise LaunchError(
                f"No se pudo iniciar '{name}' mediante su lanzador de plataforma: {exc}"
            ) from exc

    # 3. Ejecutable local (.exe / .bat / .lnk)
    path = Path(target)
    if not path.exists():
        raise LaunchError(
            f"No se encontró el archivo ejecutable de '{name}':\n{target}\n\n"
            "Verifica que el disco esté conectado o actualiza la ruta en Editar juego."
        )

    try:
        logger.info("Lanzando '%s': %s (args=%s)", name, path, extra_args)
        if extra_args:
            args = shlex.split(extra_args, posix=False)
            subprocess.Popen([str(path), *args], cwd=str(path.parent))
        else:
            os.startfile(str(path))  # type: ignore[attr-defined]
    except OSError as exc:
        raise LaunchError(f"Error del sistema al ejecutar '{name}': {exc}") from exc


def launch(target: str) -> None:
    """Compatibilidad hacia atrás con el prototipo inicial."""
    launch_game({"name": Path(target).name if target else "Juego", "launch_target": target})
