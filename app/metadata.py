"""Caché local de portadas/fondos, metadatos reales de Steam y arte alternativo elegante."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from app.config_manager import get_images_dir, load_config
from app.logging_config import get_logger

logger = get_logger("metadata")

PLATFORM_PALETTES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    "Steam": ((10, 20, 38), (18, 52, 86), (0, 212, 255)),
    "Epic Games": ((16, 18, 28), (44, 48, 72), (168, 192, 255)),
    "Xbox / Microsoft Store": ((8, 26, 18), (18, 66, 36), (16, 185, 129)),
    "Ubisoft Connect": ((10, 22, 42), (18, 48, 92), (56, 189, 248)),
    "EA App": ((24, 14, 24), (58, 20, 42), (244, 63, 94)),
    "Battle.net": ((8, 20, 38), (12, 54, 96), (14, 165, 233)),
    "Rockstar Games": ((24, 18, 8), (64, 44, 12), (251, 191, 36)),
    "GOG Galaxy": ((22, 12, 34), (66, 26, 90), (192, 132, 252)),
    "BlueStacks / Android": ((8, 28, 32), (16, 70, 74), (45, 212, 191)),
    "Emulador": ((22, 12, 36), (62, 26, 98), (167, 139, 250)),
    "PC / Detectado": ((11, 18, 30), (20, 44, 68), (34, 211, 238)),
    "PC / Manual": ((11, 18, 30), (20, 44, 68), (56, 189, 248)),
}


def _slug(value: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip().lower()).strip("_")
    digest = hashlib.md5(value.encode("utf-8", errors="ignore")).hexdigest()[:8]
    return f"{clean[:36]}_{digest}" if clean else digest


def find_steam_local_art(steam_root: Path, app_id: str) -> tuple[str | None, str | None]:
    """Busca portada vertical y fondo hero oficiales en la caché local de Steam."""
    cache_dir = steam_root / "appcache" / "librarycache"
    if not cache_dir.exists() or not app_id:
        return None, None

    cover_candidates = [
        cache_dir / f"{app_id}_library_600x900.jpg",
        cache_dir / app_id / "library_600x900.jpg",
        cache_dir / f"{app_id}_library_capsule.jpg",
        cache_dir / app_id / "library_capsule.jpg",
        cache_dir / f"{app_id}_header.jpg",
        cache_dir / app_id / "header.jpg",
    ]
    hero_candidates = [
        cache_dir / f"{app_id}_library_hero.jpg",
        cache_dir / app_id / "library_hero.jpg",
        cache_dir / f"{app_id}_header.jpg",
        cache_dir / app_id / "header.jpg",
    ]

    cover = next((str(p) for p in cover_candidates if p.exists()), None)
    hero = next((str(p) for p in hero_candidates if p.exists()), None)
    return cover, hero


def fetch_steam_store_metadata(app_id: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Obtiene metadatos oficiales de la tienda de Steam cuando está habilitado."""
    cfg = config if config is not None else load_config()
    if not cfg.get("fetch_online_metadata", True) or not app_id:
        return {}

    try:
        import requests
    except ImportError:
        return {}

    result: dict[str, Any] = {}
    url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=spanish"
    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        payload = resp.json().get(str(app_id), {})
        if not payload.get("success"):
            return {}
        data = payload.get("data", {})
        if data.get("short_description"):
            desc = re.sub(r"<[^>]+>", "", data["short_description"]).strip()
            result["description"] = desc
        genres = [g.get("description") for g in data.get("genres", []) if g.get("description")]
        if genres:
            result["genre"] = ", ".join(genres[:3])
        release_date = data.get("release_date", {}).get("date", "")
        year_match = re.search(r"(19|20)\d{2}", release_date)
        if year_match:
            result["release_year"] = year_match.group(0)

        images_dir = get_images_dir(cfg)
        header_url = data.get("header_image")
        cover_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_600x900.jpg"
        hero_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_hero.jpg"

        cover_dest = images_dir / "covers" / f"steam_{app_id}.jpg"
        hero_dest = images_dir / "heroes" / f"steam_{app_id}_hero.jpg"

        if not cover_dest.exists():
            if _download_image(cover_url, cover_dest) or (
                header_url and _download_image(header_url, cover_dest)
            ):
                result["cover_path"] = str(cover_dest)
        else:
            result["cover_path"] = str(cover_dest)

        if not hero_dest.exists():
            if _download_image(hero_url, hero_dest) or (
                header_url and _download_image(header_url, hero_dest)
            ):
                result["hero_path"] = str(hero_dest)
        else:
            result["hero_path"] = str(hero_dest)

    except Exception as exc:
        logger.debug("No se pudieron descargar metadatos de Steam %s: %s", app_id, exc)
    return result


def _download_image(url: str, dest: Path) -> bool:
    try:
        import requests

        resp = requests.get(url, timeout=8)
        if resp.status_code == 200 and len(resp.content) > 2048:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            return True
    except Exception:
        return False
    return False


def generate_fallback_cover(
    name: str,
    platform: str,
    width: int = 360,
    height: int = 480,
    config: dict[str, Any] | None = None,
) -> str | None:
    """Genera una portada alternativa futurista elegante cuando no existe arte oficial."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None

    images_dir = get_images_dir(config)
    dest = images_dir / "covers" / f"fallback_{_slug(f'{platform}_{name}')}.png"
    if dest.exists():
        return str(dest)

    c1, c2, accent = PLATFORM_PALETTES.get(platform, PLATFORM_PALETTES["PC / Detectado"])
    img = Image.new("RGB", (width, height), c1)
    draw = ImageDraw.Draw(img)

    # Gradiente vertical suave
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(c1[0] + (c2[0] - c1[0]) * t)
        g = int(c1[1] + (c2[1] - c1[1]) * t)
        b = int(c1[2] + (c2[2] - c1[2]) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Líneas geométricas futuristas sutiles
    grid_color = (accent[0] // 5 + c1[0], accent[1] // 5 + c1[1], accent[2] // 5 + c1[2])
    for x in range(0, width, 40):
        draw.line([(x, 0), (x, height)], fill=grid_color, width=1)
    for y in range(0, height, 40):
        draw.line([(0, y), (width, y)], fill=grid_color, width=1)

    # Diagonal luminosa y marco
    draw.polygon([(0, height - 120), (width, height - 210), (width, height), (0, height)], fill=(8, 12, 20))
    draw.line([(0, 0), (width, 0)], fill=accent, width=4)
    draw.rectangle([18, 18, width - 18, height - 18], outline=(accent[0] // 2 + 20, accent[1] // 2 + 20, accent[2] // 2 + 20), width=1)

    # Iniciales estilizadas en el centro superior
    words = [w for w in re.split(r"[\s:_\-]+", name.strip()) if w]
    initials = "".join(w[0].upper() for w in words[:2]) or "GH"

    font_large = _load_font(86)
    font_title = _load_font(22)
    font_tag = _load_font(14)

    # Halo circular
    cx, cy = width // 2, int(height * 0.36)
    draw.ellipse([cx - 72, cy - 72, cx + 72, cy + 72], outline=accent, width=3)
    draw.ellipse([cx - 84, cy - 84, cx + 84, cy + 84], outline=grid_color, width=2)

    bbox = draw.textbbox((0, 0), initials, font=font_large)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw // 2, cy - th // 2 - 8), initials, font=font_large, fill=(235, 248, 255))

    # Nombre envuelto en hasta 3 líneas
    lines = _wrap_text(name.upper(), 18)[:3]
    y_text = height - 140
    for line in lines:
        tb = draw.textbbox((0, 0), line, font=font_title)
        lw = tb[2] - tb[0]
        draw.text((max(24, (width - lw) // 2), y_text), line, font=font_title, fill=(242, 247, 255))
        y_text += 28

    # Etiqueta de plataforma
    tag = platform.upper()
    tb = draw.textbbox((0, 0), tag, font=font_tag)
    lw = tb[2] - tb[0]
    draw.text(((width - lw) // 2, height - 46), tag, font=font_tag, fill=accent)

    try:
        img.save(dest, "PNG")
        return str(dest)
    except OSError as exc:
        logger.warning("No se pudo guardar portada alternativa: %s", exc)
        return None


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + (1 if current else 0) <= max_chars:
            current = f"{current} {word}".strip()
        else:
            if current:
                lines.append(current)
            current = word[:max_chars]
    if current:
        lines.append(current)
    return lines


def _load_font(size: int):
    from PIL import ImageFont

    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()
