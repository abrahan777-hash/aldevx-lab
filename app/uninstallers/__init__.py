"""Selector de estrategia de desinstalación independiente por plataforma."""

from __future__ import annotations

from typing import Any

from app.uninstallers.base import PlatformUninstaller, UninstallVerification
from app.uninstallers.bluestacks_uninstaller import BlueStacksUninstaller
from app.uninstallers.epic_uninstaller import EpicUninstaller
from app.uninstallers.standalone_uninstaller import StandaloneUninstaller
from app.uninstallers.steam_uninstaller import SteamUninstaller
from app.uninstallers.xbox_uninstaller import XboxUninstaller

_UNINSTALLERS: dict[str, PlatformUninstaller] = {
    "Steam": SteamUninstaller(),
    "Epic Games": EpicUninstaller(),
    "Xbox / Microsoft Store": XboxUninstaller(),
    "BlueStacks / Android": BlueStacksUninstaller(),
}
_DEFAULT_UNINSTALLER = StandaloneUninstaller()


def get_uninstaller_for_game(game: dict[str, Any]) -> PlatformUninstaller:
    platform = str(game.get("platform") or "")
    return _UNINSTALLERS.get(platform, _DEFAULT_UNINSTALLER)


__all__ = [
    "PlatformUninstaller",
    "UninstallVerification",
    "get_uninstaller_for_game",
]
