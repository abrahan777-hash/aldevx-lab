"""Desinstalador seguro para Epic Games Launcher."""

from __future__ import annotations

import os
import webbrowser
from pathlib import Path
from typing import Any

from app.cleanup_manager import CleanupCandidate, analyze_residuals, directory_size, is_protected_path
from app.uninstallers.base import PlatformUninstaller, UninstallVerification


class EpicUninstaller(PlatformUninstaller):
    platform_name = "Epic Games"

    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        est = (
            directory_size(install_dir)
            if install_dir and install_dir.exists() and not is_protected_path(install_dir)
            else 0
        )
        app_id = str(game.get("app_id") or "N/D")
        desc = (
            "Se abrirá Aplicaciones instaladas de Windows / Epic Games Launcher para "
            "ejecutar la desinstalación oficial sin afectar el lanzador ni otros juegos."
        )
        return "Epic Games Launcher / Windows", desc, f"AppName: {app_id}", est

    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        if os.name == "nt":
            webbrowser.open("ms-settings:appsfeatures")
        return (
            True,
            "Se abrió Aplicaciones instaladas de Windows. Desinstala el título desde allí o "
            "desde Epic Games Launcher y luego pulsa 'Verificar eliminación'.",
        )

    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        remaining_paths: list[str] = []
        residuals: list[CleanupCandidate] = []
        bytes_after = 0

        if install_dir and install_dir.exists() and not is_protected_path(install_dir):
            bytes_after = directory_size(install_dir)
            if bytes_after > 0:
                remaining_paths.append(str(install_dir))
                residuals.extend(analyze_residuals(game))

        removed = bytes_after == 0
        return UninstallVerification(
            removed_completely=removed,
            bytes_before=bytes_before,
            bytes_after=bytes_after,
            bytes_freed=max(0, bytes_before - bytes_after),
            remaining_paths=remaining_paths,
            residuals=residuals,
            status_label=(
                "Carpeta principal eliminada correctamente"
                if removed
                else "La carpeta del juego aún contiene archivos"
            ),
            notes=(
                ["Desinstalación verificada en disco."]
                if removed
                else ["Si ya desinstalaste desde Epic Games, revisa los residuos disponibles."]
            ),
        )
