"""Diálogos modernos para agregar/editar juegos y ver detalles completos."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.config_manager import load_config
from app.ui.icons import get_icon

PLATFORMS = [
    "PC / Manual",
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
]


class GameEditorDialog(QDialog):
    """Formulario para agregar manualmente o editar un videojuego existente."""

    def __init__(self, game: dict[str, Any] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.game = game
        self.setWindowTitle("Editar videojuego" if game else "Agregar videojuego")
        self.setMinimumSize(560, 560)
        self.config = load_config()
        self._build()
        if game:
            self._load_game(game)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        header = QLabel("Editar videojuego" if self.game else "Agregar videojuego a la biblioteca")
        header.setObjectName("sectionTitle")
        root.addWidget(header)

        form = QFormLayout()
        form.setSpacing(11)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Nombre oficial del videojuego")
        form.addRow("Nombre:", self.name_edit)

        self.platform_combo = QComboBox()
        self.platform_combo.addItems(PLATFORMS)
        self.platform_combo.currentTextChanged.connect(self._toggle_emulator_row)
        form.addRow("Plataforma:", self.platform_combo)

        self.emulator_combo = QComboBox()
        self.emulator_combo.addItem("Ninguno / No aplica", "")
        for emu in self.config.get("emulators", []):
            self.emulator_combo.addItem(f"{emu['name']} ({emu.get('system', '')})", emu["id"])
        form.addRow("Emulador:", self.emulator_combo)

        target_row = QHBoxLayout()
        self.target_edit = QLineEdit()
        self.target_edit.setPlaceholderText("Ruta al .exe, ROM o URI (steam://...)")
        browse_target = QPushButton("Examinar")
        browse_target.clicked.connect(self._browse_target)
        target_row.addWidget(self.target_edit, 1)
        target_row.addWidget(browse_target)
        form.addRow("Ejecutable / ROM:", target_row)

        self.args_edit = QLineEdit()
        self.args_edit.setPlaceholderText("Opcional, ej: -fullscreen -dx11")
        form.addRow("Argumentos:", self.args_edit)

        self.genre_edit = QLineEdit()
        self.genre_edit.setPlaceholderText("Ej: Acción, RPG, Aventura")
        form.addRow("Género:", self.genre_edit)

        self.year_edit = QLineEdit()
        self.year_edit.setPlaceholderText("Ej: 2024")
        form.addRow("Año:", self.year_edit)

        cover_row = QHBoxLayout()
        self.cover_edit = QLineEdit()
        self.cover_edit.setPlaceholderText("Ruta de portada local (.png, .jpg, .webp)")
        browse_cover = QPushButton("Elegir")
        browse_cover.clicked.connect(lambda: self._browse_image(self.cover_edit))
        cover_row.addWidget(self.cover_edit, 1)
        cover_row.addWidget(browse_cover)
        form.addRow("Portada:", cover_row)

        hero_row = QHBoxLayout()
        self.hero_edit = QLineEdit()
        self.hero_edit.setPlaceholderText("Imagen panorámica de fondo opcional")
        browse_hero = QPushButton("Elegir")
        browse_hero.clicked.connect(lambda: self._browse_image(self.hero_edit))
        hero_row.addWidget(self.hero_edit, 1)
        hero_row.addWidget(browse_hero)
        form.addRow("Fondo (Hero):", hero_row)

        self.desc_edit = QPlainTextEdit()
        self.desc_edit.setPlaceholderText("Descripción del videojuego (opcional)")
        self.desc_edit.setMaximumHeight(92)
        form.addRow("Descripción:", self.desc_edit)

        root.addLayout(form)
        root.addStretch()

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Guardar videojuego")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._validate_and_accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        root.addLayout(btns)

        self._toggle_emulator_row(self.platform_combo.currentText())

    def _toggle_emulator_row(self, platform: str) -> None:
        self.emulator_combo.setEnabled(platform == "Emulador")

    def _browse_target(self) -> None:
        filter_str = (
            "Juegos y ROMs (*.exe *.iso *.chd *.cso *.rvz *.gcm *.wbfs *.sfc *.smc *.nes *.gba *.n64 *.zip *.pbp);;Todos (*)"
        )
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar ejecutable o ROM", "", filter_str)
        if not path:
            return
        self.target_edit.setText(path)
        if not self.name_edit.text().strip():
            p = Path(path)
            self.name_edit.setText(p.stem if p.suffix.lower() != ".exe" else p.parent.name)

    def _browse_image(self, line_edit: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen", "", "Imágenes (*.png *.jpg *.jpeg *.webp);;Todos (*)"
        )
        if path:
            line_edit.setText(path)

    def _load_game(self, game: dict[str, Any]) -> None:
        self.name_edit.setText(str(game.get("name") or ""))
        plat = str(game.get("platform") or "PC / Manual")
        idx = self.platform_combo.findText(plat)
        if idx >= 0:
            self.platform_combo.setCurrentIndex(idx)
        emu_id = str(game.get("emulator_id") or "")
        eidx = self.emulator_combo.findData(emu_id)
        if eidx >= 0:
            self.emulator_combo.setCurrentIndex(eidx)
        self.target_edit.setText(str(game.get("launch_target") or ""))
        self.args_edit.setText(str(game.get("launch_args") or ""))
        self.genre_edit.setText(str(game.get("genre") or ""))
        self.year_edit.setText(str(game.get("release_year") or ""))
        self.cover_edit.setText(str(game.get("cover_path") or ""))
        self.hero_edit.setText(str(game.get("hero_path") or ""))
        self.desc_edit.setPlainText(str(game.get("description") or ""))

    def _validate_and_accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Campo requerido", "Ingresa el nombre del videojuego.")
            return
        if not self.target_edit.text().strip():
            QMessageBox.warning(
                self, "Campo requerido", "Selecciona un ejecutable, ROM o URI de lanzamiento."
            )
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        target = self.target_edit.text().strip()
        install_path = None
        if not target.startswith(("steam://", "com.epicgames.launcher://", "shell:")):
            install_path = str(Path(target).parent)
        platform = self.platform_combo.currentText()
        return {
            "name": self.name_edit.text().strip(),
            "platform": platform,
            "launch_target": target,
            "install_path": install_path,
            "launch_args": self.args_edit.text().strip() or None,
            "emulator_id": (self.emulator_combo.currentData() or None) if platform == "Emulador" else None,
            "genre": self.genre_edit.text().strip() or None,
            "release_year": self.year_edit.text().strip() or None,
            "cover_path": self.cover_edit.text().strip() or None,
            "hero_path": self.hero_edit.text().strip() or None,
            "description": self.desc_edit.toPlainText().strip() or None,
            "source": (self.game or {}).get("source", "manual"),
            "is_installed": 1,
        }


class GameDetailDialog(QDialog):
    """Vista detallada de un videojuego con acciones de ejecución, portadas, edición y desinstalación."""

    play_requested = Signal(dict)
    edit_requested = Signal(dict)
    favorite_requested = Signal(dict)
    delete_requested = Signal(dict)
    uninstall_requested = Signal(dict)
    refresh_art_requested = Signal(dict)
    change_art_requested = Signal(dict)

    def __init__(self, game: dict[str, Any], parent: QWidget | None = None):
        super().__init__(parent)
        self.game = game
        self.setWindowTitle(str(game.get("name") or "Detalles del juego"))
        self.setMinimumSize(780, 470)
        self._build()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(24)

        # Portada lateral
        cover_lbl = QLabel()
        cover_lbl.setFixedSize(230, 310)
        cover_lbl.setAlignment(Qt.AlignCenter)
        cover_lbl.setStyleSheet(
            "background: #101624; border: 1px solid #1f2c44; border-radius: 12px;"
        )
        cover_path = self.game.get("cover_path")
        if cover_path and Path(str(cover_path)).exists():
            pm = QPixmap(str(cover_path))
            if not pm.isNull():
                cover_lbl.setPixmap(
                    pm.scaled(226, 306, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                )
        else:
            cover_lbl.setText("SIN PORTADA")
            cover_lbl.setObjectName("muted")
        root.addWidget(cover_lbl, 0, Qt.AlignTop)

        # Columna derecha
        col = QVBoxLayout()
        col.setSpacing(10)

        title = QLabel(str(self.game.get("name") or "Sin nombre"))
        title.setStyleSheet("font-size: 24px; font-weight: 800;")
        title.setWordWrap(True)
        col.addWidget(title)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        for text in [
            str(self.game.get("platform") or "PC"),
            str(self.game.get("release_year") or "Año N/D"),
            str(self.game.get("genre") or "Género sin definir"),
        ]:
            lbl = QLabel(text)
            lbl.setObjectName("pill")
            pills.addWidget(lbl)
        pills.addStretch()
        col.addLayout(pills)

        desc = QLabel(
            str(self.game.get("description") or "Sin descripción registrada. Puedes añadir una en Editar.")
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #cbd5e1; line-height: 1.4;")
        col.addWidget(desc)

        from app.cleanup_manager import format_size

        extra_android = ""
        if self.game.get("package_name"):
            extra_android += f"<b>Paquete Android:</b> {self.game['package_name']}<br>"
        if self.game.get("instance_name"):
            extra_android += f"<b>Instancia BlueStacks:</b> {self.game['instance_name']}<br>"

        size_val = self.game.get("size_bytes")
        size_txt = format_size(int(size_val)) if size_val and int(size_val) > 0 else "No disponible"

        info_box = QLabel(
            f"<b>Origen:</b> {self.game.get('source', 'manual')}  ·  <b>Tamaño:</b> {size_txt}<br>"
            f"{extra_android}"
            f"<b>Veces jugado:</b> {self.game.get('play_count', 0)}<br>"
            f"<b>Última partida:</b> {self.game.get('last_played') or 'Nunca'}<br>"
            f"<b>Fuente de portada:</b> {self.game.get('artwork_source') or 'local / auto'}<br>"
            f"<b>Ubicación:</b> {self.game.get('install_path') or self.game.get('launch_target', '')}"
        )
        info_box.setWordWrap(True)
        info_box.setTextFormat(Qt.RichText)
        info_box.setStyleSheet(
            "background: #101624; border: 1px solid #1f2c44; border-radius: 10px; "
            "padding: 12px; color: #94a3b8; font-size: 12px;"
        )
        col.addWidget(info_box)

        col.addStretch()

        art_row = QHBoxLayout()
        art_row.setSpacing(8)
        refresh_art_btn = QPushButton("Actualizar portada")
        refresh_art_btn.setIcon(get_icon("scan", color="#e2e8f0", size=14))
        refresh_art_btn.clicked.connect(lambda: (self.refresh_art_requested.emit(self.game), self.accept()))
        change_art_btn = QPushButton("Cambiar portada")
        change_art_btn.setIcon(get_icon("image", color="#e2e8f0", size=14))
        change_art_btn.clicked.connect(lambda: (self.change_art_requested.emit(self.game), self.accept()))
        art_row.addWidget(refresh_art_btn)
        art_row.addWidget(change_art_btn)
        art_row.addStretch()
        col.addLayout(art_row)

        actions = QHBoxLayout()
        actions.setSpacing(10)

        play_btn = QPushButton("  JUGAR AHORA")
        play_btn.setObjectName("primary")
        play_btn.setIcon(get_icon("play", color="#041118", size=14))
        play_btn.setIconSize(QSize(14, 14))
        play_btn.clicked.connect(lambda: (self.play_requested.emit(self.game), self.accept()))
        actions.addWidget(play_btn)

        fav_label = "Quitar favorito" if self.game.get("is_favorite") else "Favorito"
        fav_btn = QPushButton(fav_label)
        fav_btn.setIcon(
            get_icon("star_filled" if self.game.get("is_favorite") else "star", color="#fbbf24", size=14)
        )
        fav_btn.clicked.connect(lambda: (self.favorite_requested.emit(self.game), self.accept()))
        actions.addWidget(fav_btn)

        edit_btn = QPushButton("Editar")
        edit_btn.setIcon(get_icon("edit", color="#e2e8f0", size=14))
        edit_btn.clicked.connect(lambda: (self.edit_requested.emit(self.game), self.accept()))
        actions.addWidget(edit_btn)

        if self.game.get("install_path") and Path(str(self.game["install_path"])).exists():
            open_btn = QPushButton("Carpeta")
            open_btn.setIcon(get_icon("folder", color="#e2e8f0", size=14))
            open_btn.clicked.connect(self._open_folder)
            actions.addWidget(open_btn)

        uninst_btn = QPushButton("DESINSTALAR")
        uninst_btn.setObjectName("danger")
        uninst_btn.setIcon(get_icon("trash", color="#f43f5e", size=14))
        uninst_btn.setToolTip("Desinstalar de forma segura o limpiar residuos")
        uninst_btn.clicked.connect(lambda: (self.uninstall_requested.emit(self.game), self.accept()))
        actions.addWidget(uninst_btn)

        col.addLayout(actions)
        root.addLayout(col, 1)

    def _open_folder(self) -> None:
        install_path = str(self.game.get("install_path") or "")
        if install_path and Path(install_path).exists():
            if os.name == "nt":
                os.startfile(install_path)  # type: ignore[attr-defined]
