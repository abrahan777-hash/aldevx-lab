"""Desinstalador oficial y verificación de residuos exclusivos para Steam."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Any

from app.cleanup_manager import CleanupCandidate, analyze_residuals, directory_size, is_protected_path
from app.uninstallers.base import PlatformUninstaller, UninstallVerification


def _steam_app_id(game: dict[str, Any]) -> str:
    app_id = str(game.get("app_id") or "").strip()
    if app_id.isdigit():
        return app_id
    target = str(game.get("launch_target") or "")
    if target.startswith("steam://"):
        tail = target.rstrip("/").split("/")[-1]
        if tail.isdigit():
            return tail
    return ""


def _steamapps_from_install(install_path: Path) -> Path | None:
    # Usualmente <steamapps>/common/<GameDir>
    for parent in install_path.parents:
        if parent.name.lower() == "steamapps":
            return parent
    return None


class SteamUninstaller(PlatformUninstaller):
    platform_name = "Steam"

    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        app_id = _steam_app_id(game)
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None
        est = (
            directory_size(install_dir)
            if install_dir and install_dir.exists() and not is_protected_path(install_dir)
            else 0
        )
        desc = (
            f"Se abrirá la confirmación oficial de Steam (steam://uninstall/{app_id}). "
            "Steam eliminará los archivos principales de este juego sin afectar otros "
            "títulos ni las carpetas compartidas de Steam."
        )
        return "Desinstalador oficial de Steam", desc, f"Steam AppID: {app_id or 'N/D'}", est

    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        app_id = _steam_app_id(game)
        if not app_id:
            return False, "No se encontró el AppID oficial de Steam para este videojuego."
        webbrowser.open(f"steam://uninstall/{app_id}")
        return (
            True,
            f"Se abrió el desinstalador oficial de Steam para AppID {app_id}. "
            "Completa la confirmación en Steam y luego pulsa 'Verificar eliminación'.",
        )

    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        app_id = _steam_app_id(game)
        install_raw = str(game.get("install_path") or "")
        install_dir = Path(install_raw) if install_raw else None

        remaining_paths: list[str] = []
        residuals: list[CleanupCandidate] = []
        notes: list[str] = []
        bytes_after = 0

        manifest_exists = False
        steamapps: Path | None = None
        if install_dir:
            steamapps = _steamapps_from_install(install_dir)
            if steamapps and app_id:
                manifest = steamapps / f"appmanifest_{app_id}.acf"
                if manifest.exists():
                    manifest_exists = True
                    remaining_paths.append(str(manifest))

        install_exists = bool(
            install_dir and install_dir.exists() and not is_protected_path(install_dir)
        )
        if install_exists and install_dir:
            bytes_after = directory_size(install_dir)
            if bytes_after > 0:
                remaining_paths.append(str(install_dir))
                # Si el manifiesto ya no existe, lo que queda en common/<Juego> son residuos exclusivos
                if not manifest_exists:
                    residuals.append(
                        CleanupCandidate(
                            path=str(install_dir),
                            size_bytes=bytes_after,
                            category="install_remnant",
                            is_savegame=False,
                            selected_by_default=False,
                        )
                    )
                    residuals.extend(analyze_residuals(game))

        # Residuos exclusivos de Steam indexados por AppID (nunca carpetas compartidas)
        if steamapps and app_id and not manifest_exists:
            for sub, cat in (
                ("shadercache", "cache"),
                ("compatdata", "cache"),
                ("downloading", "temp"),
            ):
                cand = steamapps / sub / app_id
                if cand.exists() and not is_protected_path(cand):
                    sz = directory_size(cand)
                    if sz > 0:
                        residuals.append(
                            CleanupCandidate(
                                path=str(cand),
                                size_bytes=sz,
                                category=cat,
                                is_savegame=False,
                                selected_by_default=False,
                            )
                        )
            steam_root = steamapps.parent
            userdata = steam_root / "userdata"
            if userdata.exists():
                try:
                    for user_dir in userdata.iterdir():
                        if not user_dir.is_dir():
                            continue
                        app_save = user_dir / app_id
                        if app_save.exists() and not is_protected_path(app_save):
                            sz = directory_size(app_save)
                            if sz > 0:
                                residuals.append(
                                    CleanupCandidate(
                                        path=str(app_save),
                                        size_bytes=sz,
                                        category="savegame",
                                        is_savegame=True,
                                        selected_by_default=False,
                                    )
                                )
                except OSError:
                    pass

        removed_completely = not manifest_exists and not (install_exists and bytes_after > 0)
        bytes_freed = max(0, bytes_before - bytes_after)

        if manifest_exists:
            status_label = "Aún instalado en Steam (esperando confirmación en Steam)"
            notes.append(
                "El manifiesto oficial appmanifest sigue presente; completa la desinstalación en la ventana de Steam."
            )
        elif install_exists and bytes_after > 0:
            status_label = "Manifiesto eliminado, quedan archivos residuales exclusivos"
            notes.append(
                "Steam ya desinstaló el juego pero quedaron archivos propios que puedes revisar y limpiar manualmente."
            )
        else:
            status_label = "Desinstalado y verificado correctamente"
            notes.append(
                "El manifiesto y la carpeta principal del juego fueron eliminados. "
                "Las partidas en Steam Cloud no se modifican."
            )

        return UninstallVerification(
            removed_completely=removed_completely,
            bytes_before=bytes_before,
            bytes_after=bytes_after,
            bytes_freed=bytes_freed,
            remaining_paths=remaining_paths,
            residuals=residuals,
            status_label=status_label,
            notes=notes,
        )
