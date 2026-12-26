"""Arquitectura extensible para gestionar emuladores de consola y Android."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from app.android_app_manager import AndroidAppManager
from app.bluestacks_detector import detect_installation
from app.detectors import emulators as rom_emulators
from app.logging_config import get_logger

logger = get_logger("emulator_manager")


@dataclass
class EmulatorDescriptor:
    """Descriptor unificado de cualquier emulador soportado por ALDEVX GAME HUB."""

    id: str
    name: str
    category: str  # "android" | "console"
    system: str
    installed: bool = False
    exe_path: str = ""
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "system": self.system,
            "installed": self.installed,
            "exe_path": self.exe_path,
            "details": self.details,
        }


class EmulatorManager:
    """Punto central para descubrir emuladores, instancias y videojuegos asociados."""

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self.bluestacks = detect_installation(self.config)
        self.android = AndroidAppManager(self.bluestacks)

    def list_emulators(self) -> list[EmulatorDescriptor]:
        items: list[EmulatorDescriptor] = []

        # BlueStacks 10 (Android)
        bs_details = (
            f"{len(self.bluestacks.instances)} instancia(s) · ADB "
            f"{'activo' if self.bluestacks.adb_enabled else 'no verificado'}"
            if self.bluestacks.is_installed
            else "No detectado"
        )
        items.append(
            EmulatorDescriptor(
                id="bluestacks",
                name="BlueStacks 10",
                category="android",
                system="Android",
                installed=self.bluestacks.is_installed,
                exe_path=str(self.bluestacks.player_exe or ""),
                details=bs_details,
            )
        )

        # Emuladores de consola configurables (PCSX2, RPCS3, PPSSPP, RetroArch, Dolphin...)
        for emu in self.config.get("emulators", []):
            exe = str(emu.get("exe_path") or "")
            items.append(
                EmulatorDescriptor(
                    id=str(emu.get("id", "")),
                    name=str(emu.get("name", "")),
                    category="console",
                    system=str(emu.get("system", "")),
                    installed=bool(exe),
                    exe_path=exe,
                    details=f"{len(emu.get('rom_dirs', []))} carpeta(s) ROM",
                )
            )
        return items

    def scan_all_emulator_games(
        self,
        progress_cb: Callable[[str], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        detectors_cfg = self.config.get("detectors", {})

        if detectors_cfg.get("bluestacks", True) and self.bluestacks.is_installed:
            bs_cfg = self.config.get("bluestacks", {})
            results.extend(
                self.android.detect_all_apps(
                    include_non_games=bool(bs_cfg.get("include_non_game_android_apps", False)),
                    progress_cb=progress_cb,
                    cancel_check=cancel_check,
                )
            )

        if detectors_cfg.get("emulators", True) and not (cancel_check and cancel_check()):
            results.extend(
                rom_emulators.detect(
                    self.config, progress_cb=progress_cb, cancel_check=cancel_check
                )
            )
        return results
