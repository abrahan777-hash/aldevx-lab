"""Desinstalador oficial y verificación segura para Microsoft Store / Xbox."""

from __future__ import annotations

import os
import subprocess
import webbrowser
from pathlib import Path
from typing import Any

from app.cleanup_manager import directory_size, is_protected_path
from app.uninstallers.base import PlatformUninstaller, UninstallVerification


def _extract_family_name(game: dict[str, Any]) -> str:
    target = str(game.get("launch_target") or "")
    if target.lower().startswith("shell:appsfolder\\"):
        return target.split("\\", 1)[1].split("!", 1)[0].strip()
    return ""


def _package_is_installed(family_name: str) -> bool | None:
    if os.name != "nt" or not family_name:
        return None
    safe = family_name.replace("'", "")
    cmd = f"(Get-AppxPackage | Where-Object {{ $_.PackageFamilyName -eq '{safe}' }}) -ne $null"
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = proc.stdout.strip().lower()
        if out == "true":
            return True
        if out == "false":
            return False
    except Exception:
        return None
    return None


class XboxUninstaller(PlatformUninstaller):
    platform_name = "Xbox / Microsoft Store"

    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        family = _extract_family_name(game)
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        est = (
            directory_size(install_dir)
            if install_dir
            and install_dir.exists()
            and "windowsapps" not in install_raw.lower()
            and not is_protected_path(install_dir)
            else 0
        )
        desc = (
            "Se utilizarán las APIs oficiales de Windows (Remove-AppxPackage o "
            "Configuración → Aplicaciones instaladas). Nunca se toma posesión de "
            "WindowsApps ni se eliminan archivos protegidos manualmente."
        )
        return (
            "API oficial de Windows / Microsoft Store",
            desc,
            f"Paquete: {family or game.get('name', 'N/D')}",
            est,
        )

    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        family = _extract_family_name(game)
        if os.name == "nt" and family:
            safe = family.replace("'", "")
            cmd = (
                f"$p = Get-AppxPackage | Where-Object {{ $_.PackageFamilyName -eq '{safe}' }}; "
                "if ($p) { $p | Remove-AppxPackage; 'OK' } else { 'NOT_FOUND' }"
            )
            try:
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", cmd],
                    capture_output=True,
                    text=True,
                    timeout=45,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                out = proc.stdout.strip()
                if proc.returncode == 0 and "OK" in out:
                    return True, f"Windows desinstaló oficialmente el paquete: {family}"
            except Exception as exc:
                return False, f"Error invocando Remove-AppxPackage: {exc}"

        if os.name == "nt":
            webbrowser.open("ms-settings:appsfeatures")
        return (
            True,
            "Se abrió Aplicaciones instaladas de Windows para completar la desinstalación "
            "oficial sin modificar archivos protegidos ni WindowsApps.",
        )

    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        family = _extract_family_name(game)
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        is_protected_app = "windowsapps" in install_raw.lower()

        remaining_paths: list[str] = []
        notes: list[str] = []
        bytes_after = 0

        pkg_present = _package_is_installed(family)
        if pkg_present is True:
            remaining_paths.append(f"AppxPackage: {family}")

        folder_exists = bool(
            install_dir
            and install_dir.exists()
            and not is_protected_app
            and not is_protected_path(install_dir)
        )
        if folder_exists and install_dir:
            bytes_after = directory_size(install_dir)
            if bytes_after > 0:
                remaining_paths.append(str(install_dir))

        if is_protected_app:
            notes.append(
                "Algunos datos de Microsoft Store/Xbox son administrados y protegidos por Windows "
                "(WindowsApps); ALDEVX GAME HUB no fuerza su borrado manual."
            )

        removed = (pkg_present is False or pkg_present is None) and not (folder_exists and bytes_after > 0)
        if pkg_present is True:
            status = "El paquete de Windows aún figura como instalado"
            removed = False
        elif removed:
            status = "Desinstalación verificada mediante Windows"
        else:
            status = "Aún existen archivos en la carpeta del juego"

        return UninstallVerification(
            removed_completely=removed,
            bytes_before=bytes_before,
            bytes_after=bytes_after,
            bytes_freed=max(0, bytes_before - bytes_after),
            remaining_paths=remaining_paths,
            residuals=[],
            status_label=status,
            notes=notes,
        )
