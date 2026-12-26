"""Gestión automática y caché local de portadas, fondos (hero) e iconos."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from app.config_manager import get_images_dir, load_config
from app.logging_config import get_logger
from app.metadata import find_steam_local_art, generate_fallback_cover

logger = get_logger("artwork_manager")


def _safe_name(prefix: str, key: str, ext: str = ".jpg") -> str:
    digest = hashlib.md5(key.encode("utf-8", errors="ignore")).hexdigest()[:12]
    return f"{prefix}_{digest}{ext}"


def download_image_cached(url: str, subdir: str, cache_key: str, config: dict[str, Any] | None = None) -> str | None:
    """Descarga una imagen solo si no existe previamente en la caché local."""
    if not url:
        return None
    images_dir = get_images_dir(config)
    target_dir = images_dir / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    ext = ".png" if ".png" in url.lower() else ".jpg"
    dest = target_dir / _safe_name(subdir, cache_key, ext=ext)

    if dest.exists() and dest.stat().st_size > 1024:
        return str(dest)

    try:
        import requests

        resp = requests.get(url, timeout=10, headers={"User-Agent": "ALDEVX-GAME-HUB/2.0"})
        if resp.status_code == 200 and len(resp.content) > 1024:
            dest.write_bytes(resp.content)
            return str(dest)
    except Exception as exc:
        logger.debug("Descarga de imagen omitida (%s): %s", url, exc)
    return None


def import_manual_artwork(source_path: str, kind: str, game_key: str, config: dict[str, Any] | None = None) -> str | None:
    """Copia una imagen local elegida por el usuario a la caché administrada."""
    src = Path(source_path)
    if not src.exists():
        return None
    subdir = "heroes" if kind == "hero" else "covers"
    images_dir = get_images_dir(config)
    dest_dir = images_dir / subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / _safe_name("manual", f"{game_key}_{src.name}", ext=src.suffix.lower() or ".png")
    try:
        shutil.copy2(src, dest)
        return str(dest)
    except OSError as exc:
        logger.warning("No se pudo copiar portada manual: %s", exc)
        return None


def resolve_steam_artwork(app_id: str, steam_root: Path | None = None, config: dict[str, Any] | None = None) -> dict[str, str]:
    """Obtiene portada y hero de Steam priorizando caché local y luego CDN oficial."""
    result: dict[str, str] = {}
    if not app_id:
        return result

    if steam_root and steam_root.exists():
        local_cover, local_hero = find_steam_local_art(steam_root, app_id)
        if local_cover:
            result["cover_path"] = local_cover
        if local_hero:
            result["hero_path"] = local_hero

    cfg = config if config is not None else load_config()
    if cfg.get("fetch_online_metadata", True):
        if "cover_path" not in result:
            cover = download_image_cached(
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_600x900.jpg",
                "covers",
                f"steam_cover_{app_id}",
                cfg,
            ) or download_image_cached(
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/header.jpg",
                "covers",
                f"steam_header_{app_id}",
                cfg,
            )
            if cover:
                result["cover_path"] = cover
        if "hero_path" not in result:
            hero = download_image_cached(
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_hero.jpg",
                "heroes",
                f"steam_hero_{app_id}",
                cfg,
            ) or download_image_cached(
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/header.jpg",
                "heroes",
                f"steam_header_hero_{app_id}",
                cfg,
            )
            if hero:
                result["hero_path"] = hero

    if result:
        result["artwork_source"] = "steam_official"
    return result


def ensure_cover_or_placeholder(game: dict[str, Any], config: dict[str, Any] | None = None) -> str | None:
    """Conserva portada existente válida o crea un marcador visual elegante."""
    existing = game.get("cover_path")
    if existing and Path(str(existing)).exists():
        return str(existing)
    return generate_fallback_cover(
        str(game.get("name") or "Juego"),
        str(game.get("platform") or "PC / Detectado"),
        config=config,
    )
