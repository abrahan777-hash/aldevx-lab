"""Interfaz base y estructuras de verificación para desinstaladores por plataforma."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.cleanup_manager import CleanupCandidate


@dataclass
class UninstallVerification:
    """Resultado honesto y verificable posterior a una desinstalación."""

    removed_completely: bool
    bytes_before: int
    bytes_after: int
    bytes_freed: int
    remaining_paths: list[str] = field(default_factory=list)
    residuals: list[CleanupCandidate] = field(default_factory=list)
    status_label: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "removed_completely": self.removed_completely,
            "bytes_before": self.bytes_before,
            "bytes_after": self.bytes_after,
            "bytes_freed": self.bytes_freed,
            "remaining_paths": self.remaining_paths,
            "residuals": [r.to_dict() for r in self.residuals],
            "status_label": self.status_label,
            "notes": self.notes,
        }


class PlatformUninstaller(ABC):
    """Contrato común para desinstalar un juego individual sin afectar su plataforma."""

    platform_name: str = "Genérico"

    @abstractmethod
    def describe(self, game: dict[str, Any]) -> tuple[str, str, str, int]:
        """Devuelve (method_label, method_description, identifier_display, estimated_bytes)."""

    @abstractmethod
    def start_official_uninstall(
        self, game: dict[str, Any], config: dict[str, Any] | None = None
    ) -> tuple[bool, str]:
        """Invoca el mecanismo oficial de desinstalación de la plataforma."""

    @abstractmethod
    def verify_removed(
        self,
        game: dict[str, Any],
        bytes_before: int,
        config: dict[str, Any] | None = None,
    ) -> UninstallVerification:
        """Comprueba si la instalación principal desapareció y busca residuos exclusivos."""

    def official_uninstaller_path(self, game: dict[str, Any]) -> Path | None:
        return None
