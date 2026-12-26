"""Desinstalador oficial ADB para aplicaciones Android en BlueStacks 10."""

from __future__ import annotations

from typing import Any

from app.android_app_manager import AndroidAppManager
from app.bluestacks_detector import detect_installation
from app.uninstallers.base import PlatformUninstaller, UninstallVerification


class BlueStacksUninstaller(PlatformUninstaller):
    platform_name = "BlueStacks / Android"

    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        pkg = str(game.get("package_name") or game.get("app_id") or "")
        inst = str(game.get("instance_name") or "Pie64")
        desc = (
            "Se ejecutará 'adb uninstall' únicamente sobre este paquete Android y sus datos "
            "privados dentro de BlueStacks. BlueStacks y tus demás juegos seguirán intactos."
        )
        return (
            "Desinstalación oficial Android (ADB)",
            desc,
            f"Instancia: {inst} · Paquete: {pkg or 'N/D'}",
            0,
        )

    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        pkg = str(game.get("package_name") or game.get("app_id") or "")
        inst_id = str(game.get("instance_name") or "Pie64")
        bs = detect_installation(config)
        if not bs.is_installed:
            return False, "BlueStacks 10 no está instalado o no se detectó HD-Player.exe."
        mgr = AndroidAppManager(bs)
        return mgr.uninstall_android_app(inst_id, pkg)

    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        pkg = str(game.get("package_name") or game.get("app_id") or "")
        inst_id = str(game.get("instance_name") or "Pie64")
        bs = detect_installation(config)
        mgr = AndroidAppManager(bs)
        inst = next((i for i in bs.instances if i.instance_id == inst_id), None)

        if not inst or not mgr.is_instance_running(inst):
            return UninstallVerification(
                removed_completely=False,
                bytes_before=bytes_before,
                bytes_after=0,
                bytes_freed=0,
                status_label="No se pudo verificar (instancia apagada o sin ADB)",
                notes=[
                    "Enciende la instancia en BlueStacks con ADB habilitado para confirmar "
                    "que el paquete fue desinstalado."
                ],
            )

        installed_pkgs = mgr.list_installed_packages(inst)
        still_there = pkg in installed_pkgs
        return UninstallVerification(
            removed_completely=not still_there,
            bytes_before=bytes_before,
            bytes_after=0,
            bytes_freed=0,
            remaining_paths=[f"Android:{inst_id}/{pkg}"] if still_there else [],
            residuals=[],
            status_label=(
                "Paquete Android eliminado y verificado en BlueStacks"
                if not still_there
                else "El paquete Android aún aparece instalado"
            ),
            notes=(
                ["BlueStacks y el resto de tus aplicaciones Android permanecen intactos."]
                if not still_there
                else ["Verifica manualmente en BlueStacks si la aplicación sigue instalada."]
            ),
        )
