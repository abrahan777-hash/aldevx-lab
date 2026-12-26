"""Orquestador de desinstalación profunda y verificada por plataforma."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.cleanup_manager import CleanupCandidate, analyze_residuals, delete_verified_paths
from app.db import delete_game, log_uninstall
from app.logging_config import get_logger
from app.uninstallers import UninstallVerification, get_uninstaller_for_game

logger = get_logger("uninstall_manager")


@dataclass
class UninstallPlan:
    """Resumen previo que se muestra al usuario antes de desinstalar."""

    game: dict[str, Any]
    platform: str
    identifier_display: str
    install_path: str
    estimated_bytes: int
    method_label: str
    method_description: str
    official_uninstaller: str | None
    residuals: list[CleanupCandidate]


def build_uninstall_plan(game: dict[str, Any]) -> UninstallPlan:
    """Inspecciona el juego mediante su desinstalador de plataforma sin modificar archivos."""
    uninstaller = get_uninstaller_for_game(game)
    method_label, method_desc, identifier, est_bytes = uninstaller.describe(game)
    official_path = uninstaller.official_uninstaller_path(game)
    residuals = analyze_residuals(game)
    return UninstallPlan(
        game=game,
        platform=str(game.get("platform") or "PC"),
        identifier_display=identifier,
        install_path=str(game.get("install_path") or game.get("launch_target") or ""),
        estimated_bytes=est_bytes,
        method_label=method_label,
        method_description=method_desc,
        official_uninstaller=str(official_path) if official_path else None,
        residuals=residuals,
    )


def start_official_uninstall(
    plan: UninstallPlan,
    config: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Paso 1: invoca el desinstalador oficial sin borrar la entrada de la biblioteca."""
    uninstaller = get_uninstaller_for_game(plan.game)
    ok, msg = uninstaller.start_official_uninstall(plan.game, config=config)
    logger.info(
        "Desinstalación oficial iniciada [%s] %s -> ok=%s | %s",
        plan.platform,
        plan.game.get("name"),
        ok,
        msg,
    )
    return ok, msg


def verify_uninstall(
    plan: UninstallPlan,
    config: dict[str, Any] | None = None,
) -> UninstallVerification:
    """Paso 2: verifica si los archivos/manifiestos/paquetes fueron eliminados y mide espacio liberado."""
    uninstaller = get_uninstaller_for_game(plan.game)
    result = uninstaller.verify_removed(plan.game, bytes_before=plan.estimated_bytes, config=config)
    logger.info(
        "Verificación post-desinstalación [%s] %s -> removed=%s freed=%d bytes",
        plan.platform,
        plan.game.get("name"),
        result.removed_completely,
        result.bytes_freed,
    )
    return result


def cleanup_selected_residuals(selected_paths: list[str]) -> dict[str, Any]:
    """Paso 3: elimina únicamente rutas verificadas y autorizadas explícitamente."""
    return delete_verified_paths(selected_paths)


def finalize_uninstall(
    plan: UninstallPlan,
    verification: UninstallVerification | None = None,
    cleanup_result: dict[str, Any] | None = None,
    remove_from_library: bool = True,
) -> dict[str, Any]:
    """Paso 4: actualiza la biblioteca si se solicita y registra el historial completo."""
    name = str(plan.game.get("name") or "Videojuego")
    game_id = plan.game.get("id")
    messages: list[str] = []

    freed_total = 0
    if verification:
        freed_total += int(verification.bytes_freed)
        messages.append(verification.status_label)
    if cleanup_result:
        freed_total += int(cleanup_result.get("freed_bytes", 0))
        if cleanup_result.get("deleted"):
            messages.append(f"Residuos eliminados: {len(cleanup_result['deleted'])}")
        if cleanup_result.get("skipped"):
            messages.append(f"Rutas omitidas por protección: {len(cleanup_result['skipped'])}")
        if cleanup_result.get("errors"):
            messages.append(f"Errores de limpieza: {len(cleanup_result['errors'])}")

    removed_entry = False
    if remove_from_library and game_id is not None:
        delete_game(int(game_id))
        removed_entry = True
        messages.append(f"'{name}' retirado de la biblioteca de ALDEVX GAME HUB.")

    status = "verificado" if (verification and verification.removed_completely) else "registrado"
    summary = " | ".join(messages) or "Operación finalizada."
    try:
        log_uninstall(
            game_name=name,
            platform=plan.platform,
            status=status,
            freed_bytes=freed_total,
            summary=summary,
        )
    except Exception as exc:
        logger.debug("No se pudo registrar log de desinstalación: %s", exc)

    return {
        "success": True,
        "removed_from_library": removed_entry,
        "freed_bytes": freed_total,
        "messages": messages,
        "summary": summary,
    }


def execute_uninstall(
    plan: UninstallPlan,
    selected_residuals: list[str] | None = None,
    remove_from_library: bool = True,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atajo síncrono compatible con llamadas directas o pruebas."""
    ok, msg = start_official_uninstall(plan, config=config)
    verification = verify_uninstall(plan, config=config)
    cleanup_result = cleanup_selected_residuals(selected_residuals or []) if selected_residuals else None
    final = finalize_uninstall(
        plan,
        verification=verification,
        cleanup_result=cleanup_result,
        remove_from_library=remove_from_library and ok,
    )
    final["success"] = ok
    final["messages"].insert(0, msg)
    final["verification"] = verification.to_dict()
    final["cleanup"] = cleanup_result
    return final
