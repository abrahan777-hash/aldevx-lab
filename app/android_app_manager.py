"""Gestor de aplicaciones Android mediante ADB oficial de BlueStacks."""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from app.bluestacks_detector import (
    IGNORED_ANDROID_PACKAGES,
    BlueStacksInstallation,
    BlueStacksInstance,
    detect_installation,
    read_app_cache_entries,
)
from app.logging_config import get_logger

logger = get_logger("android_app_manager")

# Paquetes conocidos de videojuegos Android populares para mejorar la clasificación
KNOWN_GAME_KEYWORDS = (
    "freefire",
    "dts.freefire",
    "pubg",
    "codm",
    "activision.callofduty",
    "supercell",
    "roblox",
    "minecraft",
    "genshin",
    "mihoyo",
    "honkai",
    "fortnite",
    "brawlstars",
    "clash",
    "amongus",
    "stumbleguys",
    "mobilelegends",
    "lol.wildrift",
    "efootball",
    "fifa",
    "ea.gp",
    "gameloft",
    "asphalt",
    "candy",
    "geometry",
    "subway",
    "temple",
    "shadowfight",
    "deadtrigger",
    "ark",
    "bloodstrike",
    "standoff",
    "arena",
    "game",
)

NON_GAME_KEYWORDS = (
    "launcher",
    "keyboard",
    "browser",
    "whatsapp",
    "telegram",
    "discord",
    "tiktok",
    "instagram",
    "facebook",
    "spotify",
    "netflix",
    "youtube",
    "zarchiver",
    "filemanager",
    "calculator",
    "calendar",
)

KNOWN_GAME_TITLES: dict[str, str] = {
    "com.dts.freefireth": "Free Fire",
    "com.dts.freefiremax": "Free Fire MAX",
    "com.roblox.client": "Roblox",
    "com.mojang.minecraftpe": "Minecraft",
    "com.activision.callofduty.shooter": "Call of Duty: Mobile",
    "com.tencent.ig": "PUBG Mobile",
    "com.supercell.clashroyale": "Clash Royale",
    "com.supercell.clashofclans": "Clash of Clans",
    "com.supercell.brawlstars": "Brawl Stars",
    "com.mihoyo.genshinimpact": "Genshin Impact",
    "com.innersloth.spacemafia": "Among Us",
    "com.kitkagames.fallbuddies": "Stumble Guys",
    "com.mobile.legends": "Mobile Legends: Bang Bang",
    "com.gameloft.android.anmp.glofta9hm": "Asphalt Legends",
    "com.netease.newspike": "Blood Strike",
    "com.robtopx.geometryjump": "Geometry Dash",
}

KNOWN_APP_TITLES: dict[str, str] = {
    "com.zhiliaoapp.musically": "TikTok",
    "com.ss.android.ugc.trill": "TikTok",
    "com.pinterest": "Pinterest",
    "com.instagram.android": "Instagram",
    "com.whatsapp": "WhatsApp",
    "com.discord": "Discord",
    "com.spotify.music": "Spotify",
    "com.netflix.mediaclient": "Netflix",
}

KNOWN_PACKAGE_TITLES: dict[str, str] = {**KNOWN_APP_TITLES, **KNOWN_GAME_TITLES}


def pretty_package_name(package_name: str, fallback_label: str | None = None) -> str:
    """Devuelve un nombre legible priorizando el mapa oficial o etiqueta obtenida."""
    if package_name in KNOWN_PACKAGE_TITLES:
        return KNOWN_PACKAGE_TITLES[package_name]
    if fallback_label and fallback_label != package_name:
        return fallback_label.strip()
    parts = [p for p in package_name.split(".") if p and p not in {"com", "org", "net", "app", "android", "client", "game"}]
    token = parts[-1] if parts else package_name
    return token.replace("_", " ").replace("-", " ").title()


def is_likely_android_game(package_name: str, app_name: str = "") -> bool:
    """Heurística conservadora para distinguir videojuegos Android de utilidades."""
    pkg_low = package_name.lower()
    if pkg_low in IGNORED_ANDROID_PACKAGES or package_name in KNOWN_APP_TITLES:
        return False
    if package_name in KNOWN_GAME_TITLES:
        return True
    if any(bad in pkg_low for bad in NON_GAME_KEYWORDS):
        return False
    hay = f"{pkg_low} {app_name.lower()}"
    return any(kw in hay for kw in KNOWN_GAME_KEYWORDS)


class AndroidAppManager:
    """Comunica con instancias BlueStacks vía HD-Adb.exe y HD-Player.exe."""

    def __init__(self, installation: BlueStacksInstallation | None = None):
        self.installation = installation or detect_installation()

    def _run_adb(self, args: list[str], timeout: int = 12) -> tuple[int, str, str]:
        adb_exe = self.installation.adb_exe
        if not adb_exe or not adb_exe.exists():
            return -1, "", "HD-Adb.exe no encontrado."
        cmd = [str(adb_exe), *args]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="ignore",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except subprocess.TimeoutExpired:
            return -2, "", "Tiempo de espera agotado al ejecutar ADB."
        except OSError as exc:
            return -3, "", str(exc)

    def endpoint(self, instance: BlueStacksInstance) -> str:
        return f"127.0.0.1:{instance.adb_port}"

    def is_instance_running(self, instance: BlueStacksInstance) -> bool:
        """Comprueba si la instancia responde por ADB."""
        ep = self.endpoint(instance)
        self._run_adb(["connect", ep], timeout=5)
        code, out, _ = self._run_adb(["devices"], timeout=5)
        if code != 0:
            return False
        for line in out.splitlines():
            if ep in line and line.strip().endswith("device"):
                return True
        return False

    def list_installed_packages(self, instance: BlueStacksInstance) -> list[str]:
        """Lista paquetes Android de terceros instalados en la instancia conectada."""
        ep = self.endpoint(instance)
        if not self.is_instance_running(instance):
            return []
        code, out, err = self._run_adb(
            ["-s", ep, "shell", "pm", "list", "packages", "-3"],
            timeout=15,
        )
        if code != 0:
            logger.debug("No se pudieron listar paquetes en %s: %s", ep, err)
            return []
        packages: list[str] = []
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                pkg = line.split("package:", 1)[1].strip()
                if pkg and pkg not in IGNORED_ANDROID_PACKAGES:
                    packages.append(pkg)
        return sorted(set(packages))

    def detect_apps_for_instance(
        self,
        instance: BlueStacksInstance,
        include_non_games: bool = False,
        progress_cb: Callable[[str], None] | None = None,
    ) -> list[dict[str, Any]]:
        """Combina AppCache local + ADB en vivo para detectar juegos Android reales."""
        combined: dict[str, dict[str, Any]] = {}

        # 1. Fuente local AppCache (no requiere instancia encendida)
        for entry in read_app_cache_entries(instance):
            pkg = entry["package_name"]
            combined[pkg] = entry

        # 2. Fuente en vivo ADB (si la instancia está encendida y ADB habilitado)
        if self.installation.adb_exe and self.is_instance_running(instance):
            if progress_cb:
                progress_cb(f"BlueStacks ({instance.display_name}): consultando paquetes vía ADB...")
            for pkg in self.list_installed_packages(instance):
                if pkg not in combined:
                    combined[pkg] = {
                        "name": pretty_package_name(pkg),
                        "package_name": pkg,
                        "instance_id": instance.instance_id,
                        "instance_name": instance.display_name,
                        "icon_path": None,
                        "source": "bluestacks_adb",
                    }
        else:
            if progress_cb:
                progress_cb(
                    f"BlueStacks ({instance.display_name}): instancia apagada o sin acceso ADB; usando caché local."
                )

        games: list[dict[str, Any]] = []
        for pkg, info in combined.items():
            name = pretty_package_name(pkg, info.get("name"))
            if not include_non_games and not is_likely_android_game(pkg, name):
                continue
            games.append(
                {
                    "name": name,
                    "platform": "BlueStacks / Android",
                    "launch_target": f"bluestacks://{instance.instance_id}/{pkg}",
                    "install_path": str(instance.engine_dir) if instance.engine_dir else str(self.installation.install_dir or ""),
                    "cover_path": info.get("icon_path"),
                    "icon_path": info.get("icon_path"),
                    "source": info.get("source", "bluestacks"),
                    "emulator_id": "bluestacks",
                    "emulator_type": "android",
                    "package_name": pkg,
                    "instance_name": instance.instance_id,
                    "app_id": pkg,
                    "app_type": "android_game",
                    "genre": "Android / BlueStacks",
                    "is_installed": 1,
                }
            )
        return games

    def detect_all_apps(
        self,
        include_non_games: bool = False,
        progress_cb: Callable[[str], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
    ) -> list[dict[str, Any]]:
        if not self.installation.is_installed:
            if progress_cb:
                progress_cb("BlueStacks 10: no se encontró una instalación activa.")
            return []
        found: list[dict[str, Any]] = []
        for instance in self.installation.instances:
            if cancel_check and cancel_check():
                break
            found.extend(
                self.detect_apps_for_instance(
                    instance, include_non_games=include_non_games, progress_cb=progress_cb
                )
            )
        logger.info("BlueStacks detector encontró %d juego(s) Android.", len(found))
        return found

    def start_instance(self, instance_id: str, wait_seconds: int = 20) -> bool:
        """Inicia una instancia de BlueStacks y espera opcionalmente a que ADB responda."""
        player = self.installation.player_exe
        if not player or not player.exists():
            return False
        try:
            logger.info("Iniciando instancia BlueStacks: %s", instance_id)
            subprocess.Popen(
                [str(player), "--instance", instance_id],
                cwd=str(player.parent),
            )
        except OSError as exc:
            logger.error("No se pudo iniciar BlueStacks (%s): %s", instance_id, exc)
            return False

        inst = next((i for i in self.installation.instances if i.instance_id == instance_id), None)
        if not inst or wait_seconds <= 0:
            return True

        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            if self.is_instance_running(inst):
                return True
            time.sleep(2)
        return True

    def launch_android_app(self, instance_id: str, package_name: str, wait_seconds: int = 20) -> None:
        """Abre un juego Android en BlueStacks iniciando la instancia si está apagada."""
        player = self.installation.player_exe
        if not player or not player.exists():
            raise RuntimeError("No se encontró HD-Player.exe de BlueStacks 10.")

        inst = next((i for i in self.installation.instances if i.instance_id == instance_id), None)
        if inst and not self.is_instance_running(inst):
            logger.info("Instancia %s apagada; iniciando BlueStacks...", instance_id)
            self.start_instance(instance_id, wait_seconds=min(wait_seconds, 12))

        cmd = [
            str(player),
            "--instance",
            instance_id,
            "--cmd",
            "launchApp",
            "--package",
            package_name,
        ]
        logger.info("Lanzando juego Android en BlueStacks: %s", " ".join(cmd))
        subprocess.Popen(cmd, cwd=str(player.parent))

    def uninstall_android_app(self, instance_id: str, package_name: str) -> tuple[bool, str]:
        """Desinstala un paquete Android mediante ADB sin afectar BlueStacks ni otros juegos."""
        if not package_name or not re.match(r"^[a-zA-Z0-9._]+$", package_name):
            return False, f"Identificador de paquete Android no válido: {package_name}"
        if package_name in IGNORED_ANDROID_PACKAGES:
            return False, "Por seguridad no se permite desinstalar paquetes del sistema de BlueStacks."

        inst = next((i for i in self.installation.instances if i.instance_id == instance_id), None)
        if not inst:
            return False, f"No se encontró la instancia de BlueStacks '{instance_id}'."

        if not self.is_instance_running(inst):
            return (
                False,
                f"La instancia '{inst.display_name}' de BlueStacks está apagada. "
                "Ábrela primero desde BlueStacks (con acceso ADB habilitado) para desinstalar la app.",
            )

        ep = self.endpoint(inst)
        code, out, err = self._run_adb(["-s", ep, "uninstall", package_name], timeout=45)
        if code == 0 and "success" in out.lower():
            logger.info("Paquete Android desinstalado correctamente: %s (%s)", package_name, ep)
            return True, f"Se desinstaló correctamente '{package_name}' de {inst.display_name}."
        return False, f"No se pudo desinstalar '{package_name}': {out or err or 'Error ADB desconocido.'}"
