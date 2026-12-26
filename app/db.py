"""Capa de persistencia SQLite para ALDEVX GAME HUB con migraciones automáticas."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.logging_config import get_logger

logger = get_logger("db")

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DB_PATH = DATA_DIR / "games.db"

_EXTRA_GAME_COLUMNS: list[tuple[str, str]] = [
    ("hero_path", "TEXT"),
    ("icon_path", "TEXT"),
    ("description", "TEXT"),
    ("genre", "TEXT"),
    ("release_year", "TEXT"),
    ("launch_args", "TEXT"),
    ("emulator_id", "TEXT"),
    ("emulator_type", "TEXT"),
    ("package_name", "TEXT"),
    ("instance_name", "TEXT"),
    ("app_id", "TEXT"),
    ("app_type", "TEXT"),
    ("uninstall_cmd", "TEXT"),
    ("size_bytes", "INTEGER"),
    ("artwork_source", "TEXT"),
    ("metadata_updated_at", "TEXT"),
    ("last_played", "TEXT"),
    ("play_count", "INTEGER NOT NULL DEFAULT 0"),
    ("is_installed", "INTEGER NOT NULL DEFAULT 1"),
    ("is_hidden", "INTEGER NOT NULL DEFAULT 0"),
    ("added_at", "TEXT"),
]


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_db_path(custom_path: Path | None = None) -> Path:
    return custom_path or DB_PATH


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    target = get_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    _ensure_schema(conn)
    return conn


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            platform TEXT NOT NULL DEFAULT 'PC',
            launch_target TEXT NOT NULL,
            install_path TEXT,
            cover_path TEXT,
            source TEXT NOT NULL DEFAULT 'manual',
            is_favorite INTEGER NOT NULL DEFAULT 0,
            UNIQUE(platform, launch_target)
        )
        """
    )

    existing_cols = {row["name"] for row in conn.execute("PRAGMA table_info(games)").fetchall()}
    for col_name, col_def in _EXTRA_GAME_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE games ADD COLUMN {col_name} {col_def}")
            logger.info("Migración SQLite: columna '%s' añadida a games", col_name)

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS scan_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            status TEXT NOT NULL,
            total_found INTEGER NOT NULL DEFAULT 0,
            total_added INTEGER NOT NULL DEFAULT 0,
            summary TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS emulators (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            system TEXT,
            exe_path TEXT,
            rom_dirs TEXT,
            extensions TEXT,
            args_template TEXT,
            enabled INTEGER NOT NULL DEFAULT 1
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS uninstall_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            performed_at TEXT NOT NULL,
            game_name TEXT NOT NULL,
            platform TEXT NOT NULL,
            status TEXT NOT NULL,
            freed_bytes INTEGER NOT NULL DEFAULT 0,
            summary TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            custom_name TEXT,
            publisher TEXT,
            version TEXT,
            install_date TEXT,
            size_bytes INTEGER,
            size_source TEXT,
            install_bytes INTEGER,
            cache_bytes INTEGER,
            data_bytes INTEGER,
            drive TEXT,
            install_location TEXT,
            launch_target TEXT,
            uninstall_string TEXT,
            quiet_uninstall_string TEXT,
            install_method TEXT NOT NULL DEFAULT 'Instalado',
            source TEXT NOT NULL DEFAULT 'registry',
            package_family_name TEXT,
            registry_key TEXT,
            icon_path TEXT,
            category TEXT NOT NULL DEFAULT 'Otros',
            custom_category TEXT,
            identity_confidence TEXT DEFAULT 'alta',
            is_installed INTEGER NOT NULL DEFAULT 1,
            last_opened TEXT,
            open_count INTEGER NOT NULL DEFAULT 0,
            added_at TEXT,
            UNIQUE(name, install_method)
        )
        """
    )

    extra_app_cols = [
        ("custom_name", "TEXT"),
        ("size_source", "TEXT"),
        ("install_bytes", "INTEGER"),
        ("cache_bytes", "INTEGER"),
        ("data_bytes", "INTEGER"),
        ("drive", "TEXT"),
        ("identity_confidence", "TEXT DEFAULT 'alta'"),
    ]
    existing_app_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(applications)").fetchall()
    }
    for col_name, col_def in extra_app_cols:
        if col_name not in existing_app_cols:
            conn.execute(f"ALTER TABLE applications ADD COLUMN {col_name} {col_def}")
            logger.info("Migración SQLite: columna '%s' añadida a applications", col_name)
    conn.commit()


def all_games(include_hidden: bool = False, db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        if include_hidden:
            rows = conn.execute(
                "SELECT * FROM games ORDER BY is_favorite DESC, name COLLATE NOCASE"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM games WHERE COALESCE(is_hidden, 0) = 0 ORDER BY is_favorite DESC, name COLLATE NOCASE"
            ).fetchall()
    return [dict(r) for r in rows]


def recent_games(limit: int = 12, db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM games
            WHERE last_played IS NOT NULL AND COALESCE(is_hidden, 0) = 0
            ORDER BY last_played DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_game(game_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    return dict(row) if row else None


def upsert_game(game: dict[str, Any], db_path: Path | None = None) -> int:
    payload = {
        "name": str(game.get("name", "")).strip() or "Juego sin nombre",
        "platform": str(game.get("platform", "PC / Detectado")).strip(),
        "launch_target": str(game.get("launch_target", "")).strip(),
        "install_path": game.get("install_path"),
        "cover_path": game.get("cover_path"),
        "hero_path": game.get("hero_path"),
        "icon_path": game.get("icon_path"),
        "source": str(game.get("source", "manual")).strip(),
        "description": game.get("description"),
        "genre": game.get("genre"),
        "release_year": str(game["release_year"]) if game.get("release_year") else None,
        "launch_args": game.get("launch_args"),
        "emulator_id": game.get("emulator_id"),
        "emulator_type": game.get("emulator_type"),
        "package_name": game.get("package_name"),
        "instance_name": game.get("instance_name"),
        "app_id": str(game["app_id"]) if game.get("app_id") else None,
        "app_type": game.get("app_type"),
        "uninstall_cmd": game.get("uninstall_cmd"),
        "size_bytes": game.get("size_bytes"),
        "artwork_source": game.get("artwork_source"),
        "metadata_updated_at": game.get("metadata_updated_at"),
        "is_installed": int(game.get("is_installed", 1)),
        "added_at": game.get("added_at") or _now_iso(),
    }
    if not payload["launch_target"]:
        raise ValueError("El juego debe tener una ruta o URI de lanzamiento.")

    with connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO games(
                name, platform, launch_target, install_path, cover_path, hero_path, icon_path,
                source, description, genre, release_year, launch_args, emulator_id,
                emulator_type, package_name, instance_name, app_id, app_type,
                uninstall_cmd, size_bytes, artwork_source, metadata_updated_at,
                is_installed, added_at
            )
            VALUES(
                :name, :platform, :launch_target, :install_path, :cover_path, :hero_path, :icon_path,
                :source, :description, :genre, :release_year, :launch_args, :emulator_id,
                :emulator_type, :package_name, :instance_name, :app_id, :app_type,
                :uninstall_cmd, :size_bytes, :artwork_source, :metadata_updated_at,
                :is_installed, :added_at
            )
            ON CONFLICT(platform, launch_target) DO UPDATE SET
                name = excluded.name,
                install_path = COALESCE(excluded.install_path, games.install_path),
                cover_path = COALESCE(excluded.cover_path, games.cover_path),
                hero_path = COALESCE(excluded.hero_path, games.hero_path),
                icon_path = COALESCE(excluded.icon_path, games.icon_path),
                description = COALESCE(excluded.description, games.description),
                genre = COALESCE(excluded.genre, games.genre),
                release_year = COALESCE(excluded.release_year, games.release_year),
                launch_args = COALESCE(excluded.launch_args, games.launch_args),
                emulator_id = COALESCE(excluded.emulator_id, games.emulator_id),
                emulator_type = COALESCE(excluded.emulator_type, games.emulator_type),
                package_name = COALESCE(excluded.package_name, games.package_name),
                instance_name = COALESCE(excluded.instance_name, games.instance_name),
                app_id = COALESCE(excluded.app_id, games.app_id),
                app_type = COALESCE(excluded.app_type, games.app_type),
                artwork_source = COALESCE(excluded.artwork_source, games.artwork_source),
                metadata_updated_at = COALESCE(excluded.metadata_updated_at, games.metadata_updated_at),
                is_installed = excluded.is_installed
            """,
            payload,
        )
        conn.commit()
        row = conn.execute(
            "SELECT id FROM games WHERE platform = ? AND launch_target = ?",
            (payload["platform"], payload["launch_target"]),
        ).fetchone()
        return int(row["id"]) if row else int(cur.lastrowid or 0)


def update_game(game_id: int, fields: dict[str, Any], db_path: Path | None = None) -> None:
    allowed = {
        "name",
        "platform",
        "launch_target",
        "install_path",
        "cover_path",
        "hero_path",
        "icon_path",
        "description",
        "genre",
        "release_year",
        "launch_args",
        "emulator_id",
        "emulator_type",
        "package_name",
        "instance_name",
        "app_id",
        "app_type",
        "uninstall_cmd",
        "size_bytes",
        "artwork_source",
        "metadata_updated_at",
        "is_favorite",
        "is_installed",
        "is_hidden",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return
    assignments = ", ".join(f"{col} = ?" for col in updates.keys())
    values = list(updates.values()) + [game_id]
    with connect(db_path) as conn:
        conn.execute(f"UPDATE games SET {assignments} WHERE id = ?", values)
        conn.commit()


def delete_game(game_id: int, db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
        conn.commit()


def toggle_favorite(game_id: int, db_path: Path | None = None) -> bool:
    with connect(db_path) as conn:
        conn.execute("UPDATE games SET is_favorite = 1 - is_favorite WHERE id = ?", (game_id,))
        row = conn.execute("SELECT is_favorite FROM games WHERE id = ?", (game_id,)).fetchone()
        conn.commit()
    return bool(row["is_favorite"]) if row else False


def record_launch(game_id: int, db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE games
            SET last_played = ?, play_count = COALESCE(play_count, 0) + 1
            WHERE id = ?
            """,
            (_now_iso(), game_id),
        )
        conn.commit()


def count_stats(db_path: Path | None = None) -> dict[str, int]:
    with connect(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM games WHERE COALESCE(is_hidden, 0) = 0").fetchone()[0]
        favorites = conn.execute(
            "SELECT COUNT(*) FROM games WHERE is_favorite = 1 AND COALESCE(is_hidden, 0) = 0"
        ).fetchone()[0]
        installed = conn.execute(
            "SELECT COUNT(*) FROM games WHERE COALESCE(is_installed, 1) = 1 AND COALESCE(is_hidden, 0) = 0"
        ).fetchone()[0]
        recent = conn.execute(
            "SELECT COUNT(*) FROM games WHERE last_played IS NOT NULL AND COALESCE(is_hidden, 0) = 0"
        ).fetchone()[0]
    return {"total": total, "favorites": favorites, "installed": installed, "recent": recent}


def log_scan(
    started_at: str,
    finished_at: str,
    status: str,
    total_found: int,
    total_added: int,
    summary: str,
    db_path: Path | None = None,
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO scan_logs(started_at, finished_at, status, total_found, total_added, summary)
            VALUES(?, ?, ?, ?, ?, ?)
            """,
            (started_at, finished_at, status, total_found, total_added, summary),
        )
        conn.commit()


def get_scan_logs(limit: int = 15, db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM scan_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def log_uninstall(
    game_name: str,
    platform: str,
    status: str,
    freed_bytes: int,
    summary: str,
    db_path: Path | None = None,
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO uninstall_logs(performed_at, game_name, platform, status, freed_bytes, summary)
            VALUES(?, ?, ?, ?, ?, ?)
            """,
            (_now_iso(), game_name, platform, status, freed_bytes, summary),
        )
        conn.commit()


def get_uninstall_logs(limit: int = 20, db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM uninstall_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# --- Gestión de aplicaciones instaladas (ALDEVX PC HUB) ---
def upsert_app(app: dict[str, Any], db_path: Path | None = None) -> int:
    payload = {
        "name": str(app.get("name", "")).strip() or "Aplicación sin identificar",
        "publisher": app.get("publisher"),
        "version": app.get("version"),
        "install_date": app.get("install_date"),
        "size_bytes": app.get("size_bytes"),
        "size_source": app.get("size_source"),
        "install_bytes": app.get("install_bytes"),
        "cache_bytes": app.get("cache_bytes"),
        "data_bytes": app.get("data_bytes"),
        "drive": app.get("drive"),
        "install_location": app.get("install_location"),
        "launch_target": app.get("launch_target"),
        "uninstall_string": app.get("uninstall_string"),
        "quiet_uninstall_string": app.get("quiet_uninstall_string"),
        "install_method": str(app.get("install_method") or "Instalado"),
        "source": str(app.get("source") or "registry"),
        "package_family_name": app.get("package_family_name"),
        "registry_key": app.get("registry_key"),
        "icon_path": app.get("icon_path"),
        "category": str(app.get("category") or "Otros"),
        "custom_category": app.get("custom_category"),
        "identity_confidence": str(app.get("identity_confidence") or "alta"),
        "is_installed": int(app.get("is_installed", 1)),
        "added_at": app.get("added_at") or _now_iso(),
    }
    with connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO applications(
                name, publisher, version, install_date, size_bytes, size_source,
                install_bytes, cache_bytes, data_bytes, drive, install_location,
                launch_target, uninstall_string, quiet_uninstall_string, install_method,
                source, package_family_name, registry_key, icon_path, category,
                custom_category, identity_confidence, is_installed, added_at
            )
            VALUES(
                :name, :publisher, :version, :install_date, :size_bytes, :size_source,
                :install_bytes, :cache_bytes, :data_bytes, :drive, :install_location,
                :launch_target, :uninstall_string, :quiet_uninstall_string, :install_method,
                :source, :package_family_name, :registry_key, :icon_path, :category,
                :custom_category, :identity_confidence, :is_installed, :added_at
            )
            ON CONFLICT(name, install_method) DO UPDATE SET
                publisher = COALESCE(excluded.publisher, applications.publisher),
                version = COALESCE(excluded.version, applications.version),
                install_date = COALESCE(excluded.install_date, applications.install_date),
                size_bytes = COALESCE(excluded.size_bytes, applications.size_bytes),
                size_source = COALESCE(excluded.size_source, applications.size_source),
                install_bytes = COALESCE(excluded.install_bytes, applications.install_bytes),
                cache_bytes = COALESCE(excluded.cache_bytes, applications.cache_bytes),
                data_bytes = COALESCE(excluded.data_bytes, applications.data_bytes),
                drive = COALESCE(excluded.drive, applications.drive),
                install_location = COALESCE(excluded.install_location, applications.install_location),
                launch_target = COALESCE(excluded.launch_target, applications.launch_target),
                uninstall_string = COALESCE(excluded.uninstall_string, applications.uninstall_string),
                quiet_uninstall_string = COALESCE(excluded.quiet_uninstall_string, applications.quiet_uninstall_string),
                package_family_name = COALESCE(excluded.package_family_name, applications.package_family_name),
                registry_key = COALESCE(excluded.registry_key, applications.registry_key),
                icon_path = COALESCE(excluded.icon_path, applications.icon_path),
                category = excluded.category,
                identity_confidence = excluded.identity_confidence,
                is_installed = excluded.is_installed
            """,
            payload,
        )
        conn.commit()
        row = conn.execute(
            "SELECT id FROM applications WHERE name = ? AND install_method = ?",
            (payload["name"], payload["install_method"]),
        ).fetchone()
        return int(row["id"]) if row else int(cur.lastrowid or 0)


def all_apps(db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM applications ORDER BY name COLLATE NOCASE"
        ).fetchall()
    return [dict(r) for r in rows]


def recent_installed_apps(limit: int = 8, db_path: Path | None = None) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM applications
            WHERE install_date IS NOT NULL AND install_date != ''
            ORDER BY install_date DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_app(app_id: int, fields: dict[str, Any], db_path: Path | None = None) -> None:
    allowed = {
        "custom_name",
        "category",
        "custom_category",
        "icon_path",
        "launch_target",
        "is_installed",
        "size_bytes",
        "size_source",
        "drive",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return
    assignments = ", ".join(f"{col} = ?" for col in updates.keys())
    with connect(db_path) as conn:
        conn.execute(f"UPDATE applications SET {assignments} WHERE id = ?", list(updates.values()) + [app_id])
        conn.commit()


def clear_apps_by_source(source: str, db_path: Path | None = None) -> None:
    """Elimina entradas obsoletas de Store/Appx sin nombre manual al re-escanear."""
    with connect(db_path) as conn:
        conn.execute(
            "DELETE FROM applications WHERE source = ? AND (custom_name IS NULL OR custom_name = '')",
            (source,),
        )
        conn.commit()


def record_app_open(app_id: int, db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE applications SET last_opened = ?, open_count = COALESCE(open_count, 0) + 1 WHERE id = ?",
            (_now_iso(), app_id),
        )
        conn.commit()


def delete_app(app_id: int, db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        conn.commit()


def count_app_stats(db_path: Path | None = None) -> dict[str, int]:
    with connect(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        known_size = conn.execute(
            "SELECT COALESCE(SUM(size_bytes), 0) FROM applications WHERE size_bytes IS NOT NULL"
        ).fetchone()[0]
        store = conn.execute(
            "SELECT COUNT(*) FROM applications WHERE install_method = 'Microsoft Store'"
        ).fetchone()[0]
        portable = conn.execute(
            "SELECT COUNT(*) FROM applications WHERE install_method = 'Portable'"
        ).fetchone()[0]
    return {
        "total": int(total),
        "known_size_bytes": int(known_size),
        "store": int(store),
        "portable": int(portable),
    }


def clear_games(db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM games")
        conn.commit()
    logger.info("Base de datos de juegos vaciada por el usuario.")


def export_library_json(dest_path: Path, db_path: Path | None = None) -> int:
    games = all_games(include_hidden=True, db_path=db_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text(json.dumps(games, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(games)


def save_emulators_db(emulators: list[dict[str, Any]], db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        for emu in emulators:
            conn.execute(
                """
                INSERT INTO emulators(id, name, system, exe_path, rom_dirs, extensions, args_template, enabled)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    system = excluded.system,
                    exe_path = excluded.exe_path,
                    rom_dirs = excluded.rom_dirs,
                    extensions = excluded.extensions,
                    args_template = excluded.args_template,
                    enabled = excluded.enabled
                """,
                (
                    emu["id"],
                    emu["name"],
                    emu.get("system", ""),
                    emu.get("exe_path", ""),
                    json.dumps(emu.get("rom_dirs", []), ensure_ascii=False),
                    json.dumps(emu.get("extensions", []), ensure_ascii=False),
                    emu.get("args_template", '"{rom}"'),
                    int(bool(emu.get("enabled", True))),
                ),
            )
        conn.commit()
