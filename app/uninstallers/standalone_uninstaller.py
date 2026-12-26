"""Desinstalador seguro para videojuegos independientes de PC y ROMs de emuladores."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from app.cleanup_manager import CleanupCandidate, analyze_residuals, directory_size, is_protected_path
from app.uninstallers.base import PlatformUninstaller, UninstallVerification


def _find_uninstaller(install_dir: Path) -> Path | None:
    if not install_dir.exists() or is_protected_path(install_dir):
        return None
    try:
        for item in install_dir.iterdir():
            if item.is_file() and item.suffix.lower() == ".exe":
                low = item.name.lower()
                if low.startswith(("unins", "uninstall")) or "uninstaller" in low:
                    return item
    except OSError:
        pass
    return None


class StandaloneUninstaller(PlatformUninstaller):
    platform_name = "PC / Independiente"

    def official_uninstaller_path(self, game: dict[str, Any]) -> Path | None:
        install_raw = str(game.get("install_path") or "")
        return _find_uninstaller(Path(install_raw)) if install_raw else None

    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        platform = str(game.get("platform") or "PC")
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        est = (
            directory_size(install_dir)
            if install_dir and install_dir.exists() and not is_protected_path(install_dir)
            else 0
        )
        if platform == "Emulador":
            return (
                "Quitar ROM de la biblioteca",
                "Solo se eliminará la entrada de ALDEVX GAME HUB. Ni el emulador ni la ROM serán borrados.",
                str(game.get("emulator_id") or "Emulador"),
                0,
            )
        unins = self.official_uninstaller_path(game)
        if unins:
            return (
                "Desinstalador oficial del juego",
                f"Se ejecutará el desinstalador propio: {unins}",
                install_raw,
                est,
            )
        return (
            "Carpeta independiente / Revisión manual",
            "No se encontró un desinstalador unins*.exe. Puedes revisar los residuos exclusivos "
            "antes de eliminar cualquier archivo.",
            install_raw or str(game.get("launch_target") or ""),
            est,
        )

    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        if str(game.get("platform") or "") == "Emulador":
            return True, "No se ejecutó desinstalador externo para ROM de emulador."
        unins = self.official_uninstaller_path(game)
        if unins and unins.exists():
            subprocess.Popen([str(unins)], cwd=str(unins.parent))
            return (
                True,
                f"Se inició el desinstalador oficial: {unins}. "
                "Cuando termine, pulsa 'Verificar eliminación'.",
            )
        return (
            True,
            "Este juego no incluye un desinstalador automático. Revisa los archivos residuales "
            "o quítalo de la biblioteca.",
        )

    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        if str(game.get("platform") or "") == "Emulador":
            return UninstallVerification(
                removed_completely=True,
                bytes_before=0,
                bytes_after=0,
                bytes_freed=0,
                status_label="Listo para quitar de la biblioteca",
                notes=["El archivo ROM y el emulador se conservan intactos."],
            )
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
                "Instalación eliminada y verificada"
                if removed
                else "La carpeta del juego aún existe en disco"
            ),
            notes=(
                ["La carpeta principal del juego ya no existe."]
                if removed
                else ["Puedes limpiar los residuos exclusivos verificados o mantener la carpeta."]
            ),
        )
