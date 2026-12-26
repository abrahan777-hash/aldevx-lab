"""Pruebas automatizadas reales para ALDEVX GAMEVERSE."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from app import (
    android_app_manager,
    artwork_manager,
    bluestacks_detector,
    cleanup_manager,
    config_manager,
    db,
    emulator_manager,
    launcher,
    metadata,
    system_stats,
    uninstall_manager,
)
from app.detectors import emulators, folders, other_launchers
from app.uninstallers import get_uninstaller_for_game


def test_db_migration_preserves_legacy_games(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE games (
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
    conn.execute(
        "INSERT INTO games(name, platform, launch_target, source, is_favorite) VALUES(?, ?, ?, ?, ?)",
        ("Juego Antiguo", "Steam", "steam://rungameid/12345", "steam", 1),
    )
    conn.commit()
    conn.close()

    games = db.all_games(db_path=db_path)
    assert len(games) == 1
    assert games[0]["name"] == "Juego Antiguo"
    assert games[0]["is_favorite"] == 1
    assert games[0]["play_count"] == 0
    assert "package_name" in games[0]

    db.record_launch(games[0]["id"], db_path=db_path)
    recents = db.recent_games(db_path=db_path)
    assert len(recents) == 1
    assert recents[0]["play_count"] == 1

    db.log_uninstall("Prueba", "Steam", "completado", 1024, "OK", db_path=db_path)
    assert len(db.get_uninstall_logs(db_path=db_path)) == 1

    export_file = tmp_path / "export.json"
    assert db.export_library_json(export_file, db_path=db_path) == 1
    assert export_file.exists()


def test_config_deep_merge_legacy(tmp_path: Path) -> None:
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text('{"scan_roots": ["D:/Juegos"], "max_scan_depth": 3}', encoding="utf-8")
    cfg = config_manager.load_config(cfg_file)
    assert cfg["scan_roots"] == ["D:/Juegos"]
    assert cfg["max_scan_depth"] == 3
    assert cfg["detectors"]["steam"] is True
    assert cfg["detectors"]["other_launchers"] is True
    assert cfg["detectors"]["bluestacks"] is True
    assert len(cfg["emulators"]) >= 5


def test_bluestacks_conf_parser_and_android_classifier() -> None:
    sample_conf = """
bst.enable_adb_access="1"
bst.instance.Pie64.display_name="BlueStacks Pie 64"
bst.instance.Pie64.adb_port="5555"
bst.instance.Nougat32.display_name="Android 7"
bst.instance.Nougat32.status.adb_port="5565"
"""
    adb_enabled, instances = bluestacks_detector.parse_bluestacks_conf(sample_conf)
    assert adb_enabled is True
    assert len(instances) == 2
    assert instances[1].display_name == "BlueStacks Pie 64"
    assert instances[1].adb_port == 5555
    assert instances[0].adb_port == 5565

    assert android_app_manager.is_likely_android_game("com.dts.freefireth") is True
    assert android_app_manager.pretty_package_name("com.dts.freefireth") == "Free Fire"
    assert android_app_manager.is_likely_android_game("com.android.settings") is False
    assert android_app_manager.is_likely_android_game("com.whatsapp") is False


def test_bluestacks_real_detection_and_emulator_manager() -> None:
    bs = bluestacks_detector.detect_installation()
    assert bs.is_installed is True
    assert bs.player_exe is not None and bs.player_exe.exists()

    mgr = emulator_manager.EmulatorManager(config_manager.load_config())
    ids = {e.id for e in mgr.list_emulators()}
    assert "bluestacks" in ids
    assert "pcsx2" in ids


def test_other_launchers_detector_runs_safely() -> None:
    items = other_launchers.detect()
    assert isinstance(items, list)


def test_cleanup_safety_protections_and_residuals(tmp_path: Path) -> None:
    assert cleanup_manager.is_protected_path(Path(r"C:\Windows\System32")) is True
    assert cleanup_manager.is_protected_path(Path(r"C:\ProgramData\BlueStacks_nxt\Engine")) is True
    assert cleanup_manager.is_protected_path(Path(r"D:\SteamLibrary\steamapps\common")) is True

    game_dir = tmp_path / "MyIndieGame"
    cache_dir = game_dir / "cache"
    saves_dir = game_dir / "saves"
    cache_dir.mkdir(parents=True)
    saves_dir.mkdir(parents=True)
    (cache_dir / "temp.bin").write_bytes(b"1" * 2048)
    (saves_dir / "slot1.sav").write_bytes(b"2" * 1024)

    game = {"name": "MyIndieGame", "platform": "PC / Manual", "install_path": str(game_dir)}
    residuals = cleanup_manager.analyze_residuals(game)
    assert len(residuals) == 2
    by_cat = {r.category: r for r in residuals}
    assert by_cat["cache"].is_savegame is False
    assert by_cat["savegame"].is_savegame is True
    assert by_cat["savegame"].selected_by_default is False

    res = cleanup_manager.delete_verified_paths([r"C:\Windows\System32"])
    assert len(res["deleted"]) == 0
    assert len(res["skipped"]) == 1


def test_steam_deep_uninstall_verification_and_residuals(tmp_path: Path) -> None:
    steam_root = tmp_path / "Steam"
    steamapps = steam_root / "steamapps"
    install_dir = steamapps / "common" / "GTA V Test"
    install_dir.mkdir(parents=True)
    manifest = steamapps / "appmanifest_271590.acf"
    manifest.write_text('"AppState" { "appid" "271590" }', encoding="utf-8")
    (install_dir / "game.bin").write_bytes(b"X" * 4096)

    shader_dir = steamapps / "shadercache" / "271590"
    shader_dir.mkdir(parents=True)
    (shader_dir / "dx.cache").write_bytes(b"C" * 1024)

    save_dir = steam_root / "userdata" / "9999" / "271590"
    save_dir.mkdir(parents=True)
    (save_dir / "profile.dat").write_bytes(b"S" * 512)

    game = {
        "name": "GTA V Test",
        "platform": "Steam",
        "app_id": "271590",
        "launch_target": "steam://rungameid/271590",
        "install_path": str(install_dir),
    }

    plan = uninstall_manager.build_uninstall_plan(game)
    assert plan.estimated_bytes == 4096
    assert uninstall_manager.verify_uninstall(plan).removed_completely is False

    manifest.unlink()
    (install_dir / "game.bin").unlink()
    install_dir.rmdir()

    v2 = uninstall_manager.verify_uninstall(plan)
    assert v2.removed_completely is True
    assert v2.bytes_freed == 4096
    cats = {r.category: r for r in v2.residuals}
    assert "cache" in cats
    assert "savegame" in cats
    assert cats["savegame"].selected_by_default is False


def test_xbox_uninstaller_respects_windowsapps_protection() -> None:
    cod_game = {
        "name": "Call of Duty",
        "platform": "Xbox / Microsoft Store",
        "install_path": r"C:\Program Files\WindowsApps\Activision.CallOfDuty_1.0_x64",
        "launch_target": r"shell:AppsFolder\Activision.CallOfDuty_abc!App",
    }
    uninst = get_uninstaller_for_game(cod_game)
    assert uninst.platform_name == "Xbox / Microsoft Store"
    plan = uninstall_manager.build_uninstall_plan(cod_game)
    assert plan.estimated_bytes == 0
    assert "WindowsApps" in plan.method_description


def test_artwork_manual_import_and_fallback(tmp_path: Path) -> None:
    cfg = {"images_dir": str(tmp_path / "cache")}
    out = metadata.generate_fallback_cover("Cyber Runner", "BlueStacks / Android", config=cfg)
    assert out is not None and Path(out).exists()
    copied = artwork_manager.import_manual_artwork(out, "cover", "test_1", config=cfg)
    assert copied is not None and Path(copied).exists()


def test_launcher_validation_errors() -> None:
    with pytest.raises(launcher.LaunchError) as exc:
        launcher.launch_game({"name": "Inexistente", "launch_target": r"Z:\no_existe\game.exe"})
    assert "No se encontró" in str(exc.value)

    with pytest.raises(launcher.LaunchError) as exc2:
        launcher.launch_game(
            {"name": "ROM Sin Emu", "platform": "Emulador", "launch_target": r"Z:\roms\test.iso"}
        )
    assert "emulador" in str(exc2.value).lower()


def test_folders_detector_filters_false_positives(tmp_path: Path) -> None:
    games_root = tmp_path / "MyGames"
    gdir = games_root / "StarQuest"
    gdir.mkdir(parents=True)
    (gdir / "setup.exe").write_bytes(b"0" * (400 * 1024))
    (gdir / "tiny.exe").write_bytes(b"0" * 1024)
    real_exe = gdir / "StarQuest.exe"
    real_exe.write_bytes(b"0" * (500 * 1024))

    cfg = {
        "scan_drives": [],
        "scan_roots": [str(games_root)],
        "scan_common_folders": False,
        "exclude_dir_names": [],
        "max_scan_depth": 3,
    }
    found = folders.detect(cfg)
    assert len(found) == 1
    assert found[0]["name"] == "StarQuest"
    assert Path(found[0]["launch_target"]) == real_exe


def test_emulator_rom_scanner(tmp_path: Path) -> None:
    rom_dir = tmp_path / "ps2_roms"
    rom_dir.mkdir()
    (rom_dir / "Shadow_Test.iso").write_bytes(b"ISO")
    (rom_dir / "readme.txt").write_text("ignore", encoding="utf-8")

    emu = {
        "id": "pcsx2",
        "name": "PCSX2",
        "system": "PlayStation 2",
        "rom_dirs": [str(rom_dir)],
        "extensions": [".iso", ".chd"],
        "enabled": True,
    }
    found = emulators.scan_roms_for_emulator(emu)
    assert len(found) == 1
    assert found[0]["emulator_id"] == "pcsx2"
    assert found[0]["name"] == "Shadow Test"


def test_real_disk_storage_summary() -> None:
    summary = system_stats.disk_storage_summary()
    assert summary["total_bytes"] > 0
    assert len(summary["drives"]) >= 1


def test_gameverse_ui_smoke_offscreen() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from app.ui import GameHubWindow
    from app.ui.uninstall_dialog import UninstallDialog

    _ = QApplication.instance() or QApplication([])
    win = GameHubWindow()
    assert "ALDEVX GAMEVERSE" in win.windowTitle()
    for section in (
        "home",
        "library",
        "steam",
        "epic",
        "xbox",
        "bluestacks",
        "emulator",
        "favorites",
        "installed",
        "settings",
    ):
        win._select_section(section)
    # Confirmar que NO existe ninguna sección de aplicaciones
    assert "apps" not in win._nav_buttons

    dlg = UninstallDialog(
        {
            "name": "Free Fire",
            "platform": "BlueStacks / Android",
            "package_name": "com.dts.freefireth",
            "instance_name": "Pie64",
            "launch_target": "bluestacks://Pie64/com.dts.freefireth",
        },
        parent=win,
    )
    assert "Free Fire" in dlg.windowTitle()
    dlg.close()
    win.close()
