"""Orquestador de escaneo en segundo plano con progreso, cancelación y registro."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from app.cleanup_manager import directory_size, is_protected_path
from app.config_manager import load_config
from app.db import log_scan, upsert_game
from app.detectors import emulators, epic, folders, other_launchers, steam, xbox
from app.emulator_manager import EmulatorManager
from app.logging_config import get_logger
from app.metadata_manager import enrich_game_metadata

logger = get_logger("scanner")


def scan_all(
    config: dict[str, Any] | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    fetch_metadata: bool = True,
) -> dict[str, Any]:
    """Ejecuta los detectores habilitados, evita duplicados y registra el resultado."""
    cfg = config if config is not None else load_config()
    detectors_cfg = cfg.get("detectors", {})
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def notify(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(pct, msg)

    emu_mgr = EmulatorManager(cfg)

    tasks: list[tuple[str, int, Callable[[], list[dict[str, Any]]]]] = []
    if detectors_cfg.get("steam", True):
        tasks.append(
            (
                "Steam",
                18,
                lambda: steam.detect(
                    progress_cb=lambda m: notify(12, m), cancel_check=cancel_check
                ),
            )
        )
    if detectors_cfg.get("epic", True):
        tasks.append(
            (
                "Epic Games",
                32,
                lambda: epic.detect(
                    progress_cb=lambda m: notify(26, m), cancel_check=cancel_check
                ),
            )
        )
    if detectors_cfg.get("xbox", True):
        tasks.append(
            (
                "Xbox / Microsoft Store",
                42,
                lambda: xbox.detect(
                    progress_cb=lambda m: notify(38, m), cancel_check=cancel_check
                ),
            )
        )
    if detectors_cfg.get("other_launchers", True):
        tasks.append(
            (
                "Otros launchers",
                54,
                lambda: other_launchers.detect(
                    progress_cb=lambda m: notify(48, m), cancel_check=cancel_check
                ),
            )
        )
    if detectors_cfg.get("bluestacks", True):
        tasks.append(
            (
                "BlueStacks / Android",
                60,
                lambda: emu_mgr.android.detect_all_apps(
                    include_non_games=bool(
                        cfg.get("bluestacks", {}).get("include_non_game_android_apps", False)
                    ),
                    progress_cb=lambda m: notify(54, m),
                    cancel_check=cancel_check,
                ),
            )
        )
    if detectors_cfg.get("emulators", True):
        tasks.append(
            (
                "Emuladores",
                72,
                lambda: emulators.detect(
                    cfg, progress_cb=lambda m: notify(66, m), cancel_check=cancel_check
                ),
            )
        )
    if detectors_cfg.get("folders", True):
        tasks.append(
            (
                "Carpetas locales",
                84,
                lambda: folders.detect(
                    cfg, progress_cb=lambda m: notify(78, m), cancel_check=cancel_check
                ),
            )
        )

    all_found: list[dict[str, Any]] = []
    per_source: dict[str, int] = {}
    cancelled = False

    for label, pct, fn in tasks:
        if cancel_check and cancel_check():
            cancelled = True
            notify(pct, "Escaneo cancelado por el usuario.")
            break
        notify(pct - 4, f"Iniciando detector: {label}...")
        try:
            items = fn()
            all_found.extend(items)
            per_source[label] = len(items)
            notify(pct, f"{label}: {len(items)} juego(s) encontrado(s).")
        except Exception as exc:
            logger.exception("Error en detector %s: %s", label, exc)
            per_source[label] = 0
            notify(pct, f"{label}: error durante la detección ({exc}).")

    priority = {
        "steam": 0,
        "epic": 1,
        "xbox": 2,
        "xbox_appx": 2,
        "bluestacks_adb": 2,
        "bluestacks_cache": 3,
        "emulator": 3,
        "folder_scan": 4,
    }
    all_found.sort(key=lambda g: priority.get(str(g.get("source", "")).split(":")[0], 5))

    deduped: list[dict[str, Any]] = []
    seen_installs: set[str] = set()
    seen_targets: set[str] = set()

    for game in all_found:
        target_key = f"{game.get('platform')}|{game.get('launch_target')}".lower()
        install_key = str(game.get("install_path") or "").lower().rstrip("\\/")
        if target_key in seen_targets:
            continue
        if install_key and game.get("source") == "folder_scan" and install_key in seen_installs:
            continue
        seen_targets.add(target_key)
        if install_key:
            seen_installs.add(install_key)
        deduped.append(game)

    added = 0
    total = len(deduped)
    for idx, game in enumerate(deduped, start=1):
        if cancel_check and cancel_check():
            cancelled = True
            break
        pct = 84 + int((idx / max(1, total)) * 15)
        notify(pct, f"Guardando ({idx}/{total}): {game['name']}")
        try:
            # Calcular tamaño real aproximado del juego cuando la carpeta no es protegida
            inst_raw = game.get("install_path")
            if (
                inst_raw
                and not game.get("size_bytes")
                and game.get("platform") != "BlueStacks / Android"
                and "windowsapps" not in str(inst_raw).lower()
            ):
                from pathlib import Path

                p = Path(str(inst_raw))
                try:
                    if p.exists() and not is_protected_path(p):
                        sz = directory_size(p)
                        if sz > 0:
                            game["size_bytes"] = sz
                except OSError:
                    pass

            if fetch_metadata:
                updates = enrich_game_metadata(game, config=cfg, force_refresh=False)
                for key, val in updates.items():
                    if val and not game.get(key):
                        game[key] = val
            upsert_game(game)
            added += 1
        except Exception as exc:
            logger.warning("No se pudo guardar '%s': %s", game.get("name"), exc)
            continue

    finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "cancelado" if cancelled else "completado"
    summary = ", ".join(f"{k}: {v}" for k, v in per_source.items()) or "Sin detectores activos"
    try:
        log_scan(started_at, finished_at, status, len(deduped), added, summary)
    except Exception as exc:
        logger.debug("No se pudo registrar log de escaneo: %s", exc)

    notify(100, f"Escaneo {status}. {added} juego(s) procesado(s).")
    return {
        "status": status,
        "found": len(deduped),
        "added": added,
        "per_source": per_source,
        "summary": summary,
    }
