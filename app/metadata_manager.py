"""Gestor unificado de metadatos oficiales y artwork para todas las plataformas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.artwork_manager import (
    download_image_cached,
    ensure_cover_or_placeholder,
    resolve_steam_artwork,
)
from app.config_manager import load_config
from app.logging_config import get_logger
from app.metadata import fetch_steam_store_metadata

logger = get_logger("metadata_manager")


def _search_steam_app_id(title: str) -> str | None:
    """Busca un AppID en la tienda pública de Steam para juegos sin ID oficial."""
    clean = re.sub(r"\s+", " ", title).strip()
    if len(clean) < 3:
        return None
    try:
        import requests

        resp = requests.get(
            "https://store.steampowered.com/api/storesearch/",
            params={"term": clean, "l": "spanish", "cc": "US"},
            timeout=8,
        )
        if resp.status_code != 200:
            return None
        items = resp.json().get("items") or []
        if not items:
            return None
        # Coincidencia estricta insensible a mayúsculas para evitar confundir títulos
        low = clean.lower()
        for item in items:
            if str(item.get("name", "")).strip().lower() == low:
                return str(item.get("id"))
        return None
    except Exception as exc:
        logger.debug("Búsqueda Steam storesearch omitida para '%s': %s", clean, exc)
        return None


def enrich_game_metadata(
    game: dict[str, Any],
    config: dict[str, Any] | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Obtiene metadatos y artwork oficial priorizando identificadores reales."""
    cfg = config if config is not None else load_config()
    updates: dict[str, Any] = {}
    platform = str(game.get("platform") or "")
    app_id = str(game.get("app_id") or "").strip()
    online_enabled = bool(cfg.get("fetch_online_metadata", True))

    # 1. Steam (ID oficial)
    if platform == "Steam" and app_id:
        art = resolve_steam_artwork(app_id, config=cfg)
        updates.update({k: v for k, v in art.items() if force_refresh or not game.get(k)})
        if online_enabled and (force_refresh or not game.get("description")):
            meta = fetch_steam_store_metadata(app_id, cfg)
            for k, v in meta.items():
                if v and (force_refresh or not game.get(k)):
                    updates[k] = v

    # 2. BlueStacks / Android (usar icono local real; si no hay y está online, buscar metadatos públicos)
    elif platform == "BlueStacks / Android":
        icon_path = game.get("icon_path")
        if icon_path and (force_refresh or not game.get("cover_path")):
            updates["cover_path"] = icon_path
            updates["artwork_source"] = "bluestacks_icon"
        if not game.get("genre"):
            updates["genre"] = "Android / Móvil"

    # 3. Epic Games / Xbox / PC (solo coincidencia exacta en Steam Store para evitar falsos positivos)
    elif online_enabled and platform in {"Epic Games", "Xbox / Microsoft Store", "PC / Detectado", "PC / Manual"}:
        matched_id = _search_steam_app_id(str(game.get("name") or ""))
        if matched_id:
            art = resolve_steam_artwork(matched_id, config=cfg)
            updates.update({k: v for k, v in art.items() if force_refresh or not game.get(k)})
            if force_refresh or not game.get("description"):
                meta = fetch_steam_store_metadata(matched_id, cfg)
                for k, v in meta.items():
                    if v and (force_refresh or not game.get(k)):
                        updates[k] = v

    # 4. Placeholder elegante si no se encontró portada oficial
    merged = {**game, **updates}
    if not merged.get("cover_path"):
        placeholder = ensure_cover_or_placeholder(merged, config=cfg)
        if placeholder:
            updates["cover_path"] = placeholder
            updates.setdefault("artwork_source", "placeholder")

    if updates:
        updates["metadata_updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return updates
