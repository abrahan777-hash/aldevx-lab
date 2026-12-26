"""Estadísticas reales del sistema (espacio libre y total en discos)."""

from __future__ import annotations

import shutil
from typing import Any

from app.config_manager import available_drives


def disk_storage_summary() -> dict[str, Any]:
    """Devuelve espacio real total, usado y disponible de todos los discos accesibles."""
    drives_info: list[dict[str, Any]] = []
    total_all = 0
    free_all = 0

    for drive in available_drives():
        try:
            usage = shutil.disk_usage(drive)
            drives_info.append(
                {
                    "drive": drive,
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                }
            )
            total_all += usage.total
            free_all += usage.free
        except OSError:
            continue

    return {
        "drives": drives_info,
        "total_bytes": total_all,
        "free_bytes": free_all,
        "used_bytes": max(0, total_all - free_all),
    }
