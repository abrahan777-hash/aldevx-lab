"""Ventana principal futurista de ALDEVX GAMEVERSE — PLAY EVERYTHING. ONE PLACE."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QSize, QThread, Signal
from PySide6.QtGui import QCursor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.artwork_manager import import_manual_artwork
from app.cleanup_manager import format_size
from app.config_manager import load_config
from app.db import (
    all_games,
    count_stats,
    delete_game,
    recent_games,
    record_launch,
    toggle_favorite,
    update_game,
    upsert_game,
)
from app.emulator_manager import EmulatorManager
from app.launcher import LaunchError, launch_game
from app.logging_config import get_logger
from app.metadata import generate_fallback_cover
from app.metadata_manager import enrich_game_metadata
from app.system_stats import disk_storage_summary
from app.ui.dialogs import GameDetailDialog, GameEditorDialog
from app.ui.icons import get_icon, render_svg_pixmap
from app.ui.scan_panel import ScanDialog
from app.ui.settings_view import SettingsView
from app.ui.theme import build_stylesheet, get_theme
from app.ui.uninstall_dialog import UninstallDialog
from app.ui.widgets import GameGridWidget, HeroBanner, StatCard

logger = get_logger("ui.main")

NAV_ITEMS: list[tuple[str, str, str]] = [
    ("home", "Inicio", "home"),
    ("library", "Mi biblioteca", "library"),
    ("steam", "Steam", "steam"),
    ("epic", "Epic Games", "epic"),
    ("xbox", "Xbox", "xbox"),
    ("bluestacks", "BlueStacks", "android"),
    ("emulator", "Emuladores", "emulator"),
    ("favorites", "Favoritos", "star"),
    ("installed", "Juegos instalados", "disk"),
    ("settings", "Configuración", "settings"),
]


class ArtworkRefreshThread(QThread):
    finished_refresh = Signal(int, dict)

    def __init__(self, game: dict[str, Any], config: dict[str, Any]):
        super().__init__()
        self.game = game
        self.config = config

    def run(self) -> None:
        updates = enrich_game_metadata(self.game, config=self.config, force_refresh=True)
        self.finished_refresh.emit(int(self.game["id"]), updates)


class GameHubWindow(QMainWindow):
    """Plataforma principal de videojuegos ALDEVX GAMEVERSE."""

    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.theme_id = str(self.config.get("theme") or "cian_neon")
        self.theme = get_theme(self.theme_id)
        self.active_section = "home"
        self._nav_buttons: dict[str, QPushButton] = {}

        self.setWindowTitle("ALDEVX GAMEVERSE — PLAY EVERYTHING. ONE PLACE.")
        assets_dir = Path(__file__).resolve().parents[2] / "assets"
        ico_file = assets_dir / "aldevx_gameverse.ico"
        if ico_file.exists():
            self.setWindowIcon(QIcon(str(ico_file)))
        else:
            self.setWindowIcon(get_icon("logo", color=self.theme["accent"], size=64))
        self.resize(1340, 840)
        self.setMinimumSize(980, 640)
        self.setStyleSheet(build_stylesheet(self.theme_id))

        self._build()
        self._select_section("home")
        self.refresh_all()

    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_sidebar())

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self._build_topbar())

        self.stack = QStackedWidget()
        self.home_page = self._build_home_page()
        self.grid_page = self._build_grid_page()
        self.settings_page = SettingsView(self.config)
        self.settings_page.config_changed.connect(self._on_config_changed)
        self.settings_page.theme_changed.connect(self._apply_theme)
        self.settings_page.library_changed.connect(self.refresh_all)

        settings_wrap = QWidget()
        sw_layout = QVBoxLayout(settings_wrap)
        sw_layout.setContentsMargins(28, 22, 28, 22)
        sw_layout.addWidget(self.settings_page)

        self.stack.addWidget(self.home_page)      # 0
        self.stack.addWidget(self.grid_page)      # 1
        self.stack.addWidget(settings_wrap)       # 2

        right.addWidget(self.stack, 1)
        shell.addLayout(right, 1)

        self.statusBar().showMessage("ALDEVX GAMEVERSE  ·  PLAY EVERYTHING. ONE PLACE.")

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(11)
        logo_lbl = QLabel()
        png_file = Path(__file__).resolve().parents[2] / "assets" / "aldevx_gameverse.png"
        if png_file.exists():
            pm = QPixmap(str(png_file))
            logo_lbl.setPixmap(pm.scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            logo_lbl.setPixmap(render_svg_pixmap("logo", color=self.theme["accent"], size=42))
        logo_lbl.setFixedSize(42, 42)
        logo_lbl.setStyleSheet("background: transparent;")
        brand_row.addWidget(logo_lbl)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        title_lbl = QLabel("ALDEVX")
        title_lbl.setObjectName("brandTitle")
        sub_lbl = QLabel("GAMEVERSE")
        sub_lbl.setObjectName("brandSub")
        brand_text.addWidget(title_lbl)
        brand_text.addWidget(sub_lbl)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        tagline = QLabel("PLAY EVERYTHING. ONE PLACE.")
        tagline.setStyleSheet(
            "font-size: 9px; font-weight: 700; letter-spacing: 1.4px; color: #64748b; background: transparent; padding-left: 2px;"
        )
        layout.addWidget(tagline)
        layout.addSpacing(18)

        for key, label, icon_name in NAV_ITEMS:
            if key == "steam":
                layout.addSpacing(8)
                cat_lbl = QLabel("PLATAFORMAS")
                cat_lbl.setStyleSheet(
                    "font-size: 9px; font-weight: 800; letter-spacing: 1.8px; color: #475569; "
                    "padding-left: 14px; padding-bottom: 2px; background: transparent;"
                )
                layout.addWidget(cat_lbl)
            elif key == "favorites":
                layout.addSpacing(8)
                cat_lbl = QLabel("COLECCIÓN")
                cat_lbl.setStyleSheet(
                    "font-size: 9px; font-weight: 800; letter-spacing: 1.8px; color: #475569; "
                    "padding-left: 14px; padding-bottom: 2px; background: transparent;"
                )
                layout.addWidget(cat_lbl)
            elif key == "settings":
                layout.addStretch()
                sep = QFrame()
                sep.setFrameShape(QFrame.HLine)
                sep.setStyleSheet(
                    "color: rgba(148,163,184,0.14); background: rgba(148,163,184,0.14); max-height: 1px;"
                )
                layout.addWidget(sep)
                layout.addSpacing(6)

            btn = QPushButton(f"  {label}")
            btn.setObjectName("navBtn")
            btn.setFixedHeight(38)
            btn.setIcon(get_icon(icon_name, color=self.theme["text_muted"], size=17))
            btn.setIconSize(QSize(17, 17))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setProperty("icon_name", icon_name)
            btn.setProperty("active", "false")
            btn.clicked.connect(lambda _=False, k=key: self._select_section(k))
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        version_lbl = QLabel("GAMEVERSE  ·  Windows")
        version_lbl.setObjectName("muted")
        version_lbl.setAlignment(Qt.AlignCenter)
        version_lbl.setStyleSheet("font-size: 11px; padding-top: 8px; background: transparent;")
        layout.addWidget(version_lbl)
        return sidebar

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(68)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(28, 12, 28, 12)
        layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setFixedHeight(40)
        self.search_input.setPlaceholderText("Buscar videojuegos por nombre, plataforma o género...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            get_icon("search", color=self.theme["text_muted"], size=16), QLineEdit.LeadingPosition
        )
        self.search_input.textChanged.connect(self._on_filter_changed)
        layout.addWidget(self.search_input, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.setFixedHeight(40)
        self.filter_combo.setMinimumWidth(148)
        self.filter_combo.addItems(
            [
                "Todas las plataformas",
                "Steam",
                "Epic Games",
                "Xbox / Microsoft Store",
                "Ubisoft Connect",
                "EA App",
                "Battle.net",
                "Rockstar Games",
                "GOG Galaxy",
                "BlueStacks / Android",
                "Emulador",
                "PC / Detectado",
                "PC / Manual",
            ]
        )
        self.filter_combo.currentTextChanged.connect(self._on_filter_changed)
        layout.addWidget(self.filter_combo)

        self.sort_combo = QComboBox()
        self.sort_combo.setFixedHeight(40)
        self.sort_combo.setMinimumWidth(118)
        self.sort_combo.addItems(["Nombre (A-Z)", "Mayor tamaño", "Menor tamaño", "Recientes"])
        self.sort_combo.currentTextChanged.connect(self._on_filter_changed)
        layout.addWidget(self.sort_combo)

        add_btn = QPushButton(" Agregar")
        add_btn.setFixedHeight(40)
        add_btn.setIcon(get_icon("plus", color=self.theme["text"], size=15))
        add_btn.setCursor(QCursor(Qt.PointingHandCursor))
        add_btn.clicked.connect(self.open_add_dialog)
        layout.addWidget(add_btn)

        self.scan_btn = QPushButton("  DETECTAR JUEGOS")
        self.scan_btn.setFixedHeight(40)
        self.scan_btn.setObjectName("primary")
        self.scan_btn.setIcon(get_icon("scan", color=self.theme["accent_text"], size=15))
        self.scan_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.scan_btn.clicked.connect(self.start_scan)
        layout.addWidget(self.scan_btn)
        return bar

    def _make_stat_card(self, label_text: str, value_text: str) -> tuple[QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("glassPanel")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 13, 16, 13)
        cl.setSpacing(4)
        k = QLabel(label_text)
        k.setStyleSheet(
            "font-size: 10px; font-weight: 800; letter-spacing: 1.2px; color: #8b9bb4; background: transparent;"
        )
        v = QLabel(value_text)
        v.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {self.theme['accent']}; background: transparent;"
        )
        cl.addWidget(k)
        cl.addWidget(v)
        return v, card

    def _build_home_page(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 22, 28, 28)
        layout.setSpacing(20)

        self.hero = HeroBanner(accent=self.theme["accent"])
        self.hero.play_requested.connect(self._launch_game)
        self.hero.details_requested.connect(self._open_details)
        self.hero.scan_requested.connect(self.start_scan)
        layout.addWidget(self.hero)

        # Rejilla limpia 3×2 de métricas para evitar desbordamiento horizontal en cualquier resolución
        metrics_grid = QGridLayout()
        metrics_grid.setContentsMargins(0, 0, 0, 0)
        metrics_grid.setHorizontalSpacing(12)
        metrics_grid.setVerticalSpacing(12)
        self.stat_games_card = StatCard("VIDEOJUEGOS", "0", "library", self.theme["accent"])
        self.stat_inst_card = StatCard("INSTALADOS", "0", "play", "#10b981")
        self.stat_fav_card = StatCard("FAVORITOS", "0", "star_filled", "#fbbf24")
        self.stat_emus_card = StatCard("EMULADORES", "0", "emulator", "#a78bfa")
        self.stat_space_card = StatCard("ESPACIO JUEGOS", "—", "disk", "#38bdf8")
        self.stat_free_card = StatCard("LIBRE EN PC", "—", "home", "#2dd4bf")
        for idx, card in enumerate(
            (
                self.stat_games_card,
                self.stat_inst_card,
                self.stat_fav_card,
                self.stat_emus_card,
                self.stat_space_card,
                self.stat_free_card,
            )
        ):
            r, c = divmod(idx, 3)
            metrics_grid.addWidget(card, r, c)
        for c in range(3):
            metrics_grid.setColumnStretch(c, 1)
        layout.addLayout(metrics_grid)

        recent_frame = QFrame()
        recent_frame.setObjectName("recentStrip")
        rf_layout = QHBoxLayout(recent_frame)
        rf_layout.setContentsMargins(16, 12, 16, 12)
        self.recent_games_box = QLabel("Aún no hay videojuegos iniciados recientemente.")
        self.recent_games_box.setWordWrap(True)
        self.recent_games_box.setTextFormat(Qt.RichText)
        self.recent_games_box.setStyleSheet("color: #cbd5e1; background: transparent;")
        rf_layout.addWidget(self.recent_games_box, 1)
        layout.addWidget(recent_frame)

        home_title = QLabel("Tu biblioteca")
        home_title.setObjectName("sectionTitle")
        layout.addWidget(home_title)

        self.home_grid = GameGridWidget(accent=self.theme["accent"])
        self._connect_grid_signals(self.home_grid)
        layout.addWidget(self.home_grid)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    def _build_grid_page(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 22, 28, 28)
        layout.setSpacing(16)

        header_row = QHBoxLayout()
        self.grid_title = QLabel("Mi biblioteca")
        self.grid_title.setObjectName("sectionTitle")
        header_row.addWidget(self.grid_title)
        header_row.addStretch()
        self.grid_count_lbl = QLabel("0 juegos")
        self.grid_count_lbl.setObjectName("pill")
        header_row.addWidget(self.grid_count_lbl)
        layout.addLayout(header_row)

        self.section_grid = GameGridWidget(accent=self.theme["accent"])
        self._connect_grid_signals(self.section_grid)
        layout.addWidget(self.section_grid)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    def _connect_grid_signals(self, grid: GameGridWidget) -> None:
        grid.play_requested.connect(self._launch_game)
        grid.details_requested.connect(self._open_details)
        grid.favorite_requested.connect(self._toggle_favorite)
        grid.uninstall_requested.connect(self._open_uninstall)
        grid.refresh_art_requested.connect(self._refresh_artwork)
        grid.change_art_requested.connect(self._change_artwork)

    def _select_section(self, key: str) -> None:
        self.active_section = key
        for k, btn in self._nav_buttons.items():
            active = k == key
            btn.setProperty("active", "true" if active else "false")
            icon_name = btn.property("icon_name")
            color = self.theme["accent"] if active else self.theme["text_muted"]
            btn.setIcon(get_icon(icon_name, color=color, size=18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if key == "home":
            self.stack.setCurrentIndex(0)
        elif key == "settings":
            self.settings_page.refresh_logs()
            self.stack.setCurrentIndex(2)
        else:
            self.stack.setCurrentIndex(1)
        self.refresh_all()

    def _on_filter_changed(self) -> None:
        if self.active_section == "settings":
            return
        self.refresh_all()

    def _filtered_games(self, for_home: bool = False) -> list[dict[str, Any]]:
        query = self.search_input.text().strip().lower()
        combo_plat = self.filter_combo.currentText()
        sort_mode = self.sort_combo.currentText()

        games = all_games(include_hidden=bool(self.config.get("show_hidden_games", False)))
        section_platform_map = {
            "steam": "Steam",
            "epic": "Epic Games",
            "xbox": "Xbox / Microsoft Store",
            "bluestacks": "BlueStacks / Android",
            "emulator": "Emulador",
        }

        result: list[dict[str, Any]] = []
        for g in games:
            if not for_home:
                if self.active_section in section_platform_map:
                    if g.get("platform") != section_platform_map[self.active_section]:
                        continue
                elif self.active_section == "favorites" and not g.get("is_favorite"):
                    continue
                elif self.active_section == "installed" and not g.get("is_installed", 1):
                    continue

            if combo_plat != "Todas las plataformas" and g.get("platform") != combo_plat:
                continue

            if query:
                haystack = f"{g.get('name', '')} {g.get('platform', '')} {g.get('genre', '')}".lower()
                if query not in haystack:
                    continue
            result.append(g)

        if sort_mode == "Mayor tamaño":
            result.sort(key=lambda x: int(x.get("size_bytes") or -1), reverse=True)
        elif sort_mode == "Menor tamaño":
            result.sort(key=lambda x: int(x["size_bytes"]) if x.get("size_bytes") else float("inf"))
        elif sort_mode == "Recientes":
            result.sort(key=lambda x: str(x.get("last_played") or ""), reverse=True)
        else:
            result.sort(key=lambda x: (not bool(x.get("is_favorite")), str(x.get("name") or "").lower()))
        return result

    def refresh_all(self) -> None:
        stats = count_stats()
        disk = disk_storage_summary()
        emus_count = len([e for e in EmulatorManager(self.config).list_emulators() if e.installed])

        all_visible = self._filtered_games(for_home=True)
        games_bytes = sum(int(g.get("size_bytes") or 0) for g in all_games())

        self.stat_games_card.set_value(str(stats["total"]))
        self.stat_inst_card.set_value(str(stats["installed"]))
        self.stat_fav_card.set_value(str(stats["favorites"]))
        self.stat_emus_card.set_value(str(emus_count))
        self.stat_space_card.set_value(format_size(games_bytes) if games_bytes > 0 else "—")
        self.stat_free_card.set_value(format_size(disk["free_bytes"]) if disk["total_bytes"] > 0 else "—")

        rec_games = recent_games(limit=5)
        if rec_games:
            lines = [
                f"• <b>{g['name']}</b> <span style='color:#8b9bb4'>({g['platform']} · {g['last_played']})</span>"
                for g in rec_games
            ]
            self.recent_games_box.setText("<b>Jugados recientemente</b><br>" + "  &nbsp;  ".join(lines))
        else:
            self.recent_games_box.setText(
                "<b>Jugados recientemente</b> · <span style='color:#8b9bb4'>Inicia un juego para construir tu historial.</span>"
            )

        featured = next((g for g in all_visible if g.get("is_favorite")), None) or (
            all_visible[0] if all_visible else None
        )
        self.hero.set_game(featured)
        self.home_grid.set_games(all_visible, accent=self.theme["accent"])

        titles = {
            "library": "Mi biblioteca",
            "steam": "Steam",
            "epic": "Epic Games",
            "xbox": "Xbox / Microsoft Store",
            "bluestacks": "BlueStacks 10 / Android",
            "emulator": "Emuladores y ROMs",
            "favorites": "Favoritos",
            "installed": "Juegos instalados",
        }
        section_games = self._filtered_games(for_home=False)
        self.grid_title.setText(titles.get(self.active_section, "Mi biblioteca"))
        self.grid_count_lbl.setText(f"{len(section_games)} juego(s)")
        self.section_grid.set_games(section_games, accent=self.theme["accent"])

        self.statusBar().showMessage(
            f"ALDEVX GAMEVERSE  ·  {stats['total']} videojuego(s)  ·  {stats['installed']} instalados"
        )

    def _launch_game(self, game: dict[str, Any]) -> None:
        try:
            launch_game(game, config=self.config)
            record_launch(int(game["id"]))
            self.statusBar().showMessage(f"Iniciando {game['name']}...")
            self.refresh_all()
            if self.config.get("minimize_on_launch", False):
                self.showMinimized()
        except LaunchError as exc:
            logger.warning("Fallo al lanzar '%s': %s", game.get("name"), exc)
            QMessageBox.warning(self, "No se pudo iniciar el juego", str(exc))
        except Exception as exc:
            logger.exception("Error inesperado al lanzar '%s': %s", game.get("name"), exc)
            QMessageBox.critical(self, "Error inesperado", str(exc))

    def _toggle_favorite(self, game: dict[str, Any]) -> None:
        toggle_favorite(int(game["id"]))
        self.refresh_all()

    def _open_details(self, game: dict[str, Any]) -> None:
        dlg = GameDetailDialog(game, parent=self)
        dlg.play_requested.connect(self._launch_game)
        dlg.edit_requested.connect(self.open_edit_dialog)
        dlg.favorite_requested.connect(self._toggle_favorite)
        dlg.delete_requested.connect(self._delete_game)
        dlg.uninstall_requested.connect(self._open_uninstall)
        dlg.refresh_art_requested.connect(self._refresh_artwork)
        dlg.change_art_requested.connect(self._change_artwork)
        dlg.exec()

    def _open_uninstall(self, game: dict[str, Any]) -> None:
        dlg = UninstallDialog(game, config=self.config, parent=self)
        dlg.uninstalled.connect(lambda _res: self.refresh_all())
        dlg.exec()

    def _refresh_artwork(self, game: dict[str, Any]) -> None:
        self.statusBar().showMessage(f"Buscando carátula y metadatos para {game['name']}...")
        self._art_thread = ArtworkRefreshThread(game, self.config)
        self._art_thread.finished_refresh.connect(self._on_artwork_refreshed)
        self._art_thread.start()

    def _on_artwork_refreshed(self, game_id: int, updates: dict[str, Any]) -> None:
        if updates:
            update_game(game_id, updates)
            self.refresh_all()
            self.statusBar().showMessage("Carátula y metadatos actualizados.")
        else:
            self.statusBar().showMessage("No se encontraron nuevas imágenes oficiales.")

    def _change_artwork(self, game: dict[str, Any]) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Cambiar portada de {game.get('name', '')}",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.webp);;Todos (*)",
        )
        if not path:
            return
        cached = import_manual_artwork(path, "cover", f"{game['id']}_{game['name']}", config=self.config)
        if cached:
            update_game(int(game["id"]), {"cover_path": cached, "artwork_source": "manual"})
            self.refresh_all()
            self.statusBar().showMessage(f"Carátula actualizada para '{game['name']}'.")

    def open_add_dialog(self) -> None:
        dlg = GameEditorDialog(parent=self)
        if dlg.exec():
            data = dlg.get_data()
            if not data.get("cover_path"):
                data["cover_path"] = generate_fallback_cover(
                    data["name"], data["platform"], config=self.config
                )
            upsert_game(data)
            self.refresh_all()
            self.statusBar().showMessage(f"'{data['name']}' agregado a la biblioteca.")

    def open_edit_dialog(self, game: dict[str, Any]) -> None:
        dlg = GameEditorDialog(game=game, parent=self)
        if dlg.exec():
            data = dlg.get_data()
            update_game(int(game["id"]), data)
            self.refresh_all()
            self.statusBar().showMessage(f"'{data['name']}' actualizado.")

    def _delete_game(self, game: dict[str, Any]) -> None:
        if self.config.get("confirm_before_delete", True):
            ans = QMessageBox.question(
                self,
                "Quitar videojuego",
                f"¿Deseas quitar '{game.get('name')}' de tu biblioteca?\n"
                "Los archivos originales en disco NO serán eliminados.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
        delete_game(int(game["id"]))
        self.refresh_all()
        self.statusBar().showMessage(f"'{game.get('name')}' quitado de la biblioteca.")

    def start_scan(self) -> None:
        dlg = ScanDialog(config=self.config, parent=self)
        dlg.scan_completed.connect(lambda _res: self.refresh_all())
        dlg.exec()
        self.settings_page.refresh_logs()

    def _on_config_changed(self, new_cfg: dict[str, Any]) -> None:
        self.config = new_cfg
        self.refresh_all()

    def _apply_theme(self, theme_id: str) -> None:
        self.theme_id = theme_id
        self.theme = get_theme(theme_id)
        self.setStyleSheet(build_stylesheet(theme_id))
        self.hero.accent = self.theme["accent"]
        self.hero.update()
        self._select_section(self.active_section)
