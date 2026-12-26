"""Sección completa de Configuración de ALDEVX GAMEVERSE."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.config_manager import available_drives, save_config
from app.db import clear_games, export_library_json, get_scan_logs, save_emulators_db, upsert_game
from app.detectors.emulators import auto_detect_emulators, scan_roms_for_emulator
from app.logging_config import LOGS_DIR
from app.metadata import generate_fallback_cover
from app.ui.theme import THEMES


class SettingsView(QWidget):
    """Panel completo de ajustes con pestañas para escaneo, emuladores, apariencia y BD."""

    config_changed = Signal(dict)
    theme_changed = Signal(str)
    library_changed = Signal()

    def __init__(self, config: dict[str, Any], parent: QWidget | None = None):
        super().__init__(parent)
        self.config = config
        self._drive_checks: dict[str, QCheckBox] = {}
        self._detector_checks: dict[str, QCheckBox] = {}
        self._build()
        self.load_from_config(config)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        title = QLabel("Configuración del sistema")
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        subtitle = QLabel("Administra discos, detectores, emuladores, apariencia y base de datos local.")
        subtitle.setObjectName("muted")
        root.addWidget(subtitle)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_scan_tab(), "Escaneo y discos")
        self.tabs.addTab(self._build_emulators_tab(), "Emuladores")
        self.tabs.addTab(self._build_appearance_tab(), "Apariencia y caché")
        self.tabs.addTab(self._build_db_tab(), "Base de datos y logs")
        root.addWidget(self.tabs, 1)

        bottom = QHBoxLayout()
        bottom.addStretch()
        save_btn = QPushButton("Guardar configuración")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self.save_all)
        bottom.addWidget(save_btn)
        root.addLayout(bottom)

    # --- TAB 1: Escaneo y discos ---
    def _build_scan_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(16)

        lbl_drives = QLabel("Discos disponibles para explorar:")
        lbl_drives.setStyleSheet("font-weight: 700;")
        layout.addWidget(lbl_drives)

        self.drives_row = QHBoxLayout()
        for drive in available_drives():
            cb = QCheckBox(drive)
            self._drive_checks[drive] = cb
            self.drives_row.addWidget(cb)
        self.drives_row.addStretch()
        layout.addLayout(self.drives_row)

        lbl_det = QLabel("Detectores activos:")
        lbl_det.setStyleSheet("font-weight: 700;")
        layout.addWidget(lbl_det)

        det_row = QHBoxLayout()
        for key, label in [
            ("steam", "Steam"),
            ("epic", "Epic Games"),
            ("xbox", "Xbox / MS Store"),
            ("other_launchers", "Ubisoft / EA / Battle.net / Rockstar / GOG"),
            ("bluestacks", "BlueStacks / Android"),
            ("emulators", "Emuladores / ROMs"),
            ("folders", "Carpetas locales"),
        ]:
            cb = QCheckBox(label)
            self._detector_checks[key] = cb
            det_row.addWidget(cb)
        det_row.addStretch()
        layout.addLayout(det_row)

        depth_row = QHBoxLayout()
        depth_row.addWidget(QLabel("Profundidad máxima de búsqueda:"))
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 8)
        depth_row.addWidget(self.depth_spin)
        self.common_cb = QCheckBox("Incluir carpetas comunes del usuario (Games / Juegos)")
        depth_row.addSpacing(20)
        depth_row.addWidget(self.common_cb)
        depth_row.addStretch()
        layout.addLayout(depth_row)

        lbl_folders = QLabel("Carpetas personalizadas de escaneo:")
        lbl_folders.setStyleSheet("font-weight: 700;")
        layout.addWidget(lbl_folders)

        self.roots_list = QListWidget()
        layout.addWidget(self.roots_list, 1)

        folder_btns = QHBoxLayout()
        add_dir_btn = QPushButton("+ Agregar carpeta")
        add_dir_btn.clicked.connect(self._add_scan_folder)
        rm_dir_btn = QPushButton("Quitar seleccionada")
        rm_dir_btn.clicked.connect(self._remove_scan_folder)
        folder_btns.addWidget(add_dir_btn)
        folder_btns.addWidget(rm_dir_btn)
        folder_btns.addStretch()
        layout.addLayout(folder_btns)
        return tab

    def _add_scan_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de videojuegos")
        if folder:
            existing = [self.roots_list.item(i).text() for i in range(self.roots_list.count())]
            if folder not in existing:
                self.roots_list.addItem(folder)

    def _remove_scan_folder(self) -> None:
        row = self.roots_list.currentRow()
        if row >= 0:
            self.roots_list.takeItem(row)

    # --- TAB 2: Emuladores ---
    def _build_emulators_tab(self) -> QWidget:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(18)

        left = QVBoxLayout()
        left.addWidget(QLabel("Emuladores configurables:"))
        self.emu_list = QListWidget()
        self.emu_list.currentRowChanged.connect(self._on_emu_selected)
        left.addWidget(self.emu_list, 1)

        auto_btn = QPushButton("Auto-detectar en PC")
        auto_btn.clicked.connect(self._auto_detect_emus)
        left.addWidget(auto_btn)
        layout.addLayout(left, 1)

        right = QFrame()
        right.setObjectName("glassPanel")
        form_wrap = QVBoxLayout(right)
        form_wrap.setContentsMargins(18, 18, 18, 18)
        form_wrap.setSpacing(10)

        self.emu_enabled_cb = QCheckBox("Habilitar emulador")
        form_wrap.addWidget(self.emu_enabled_cb)

        form = QFormLayout()
        exe_row = QHBoxLayout()
        self.emu_exe_edit = QLineEdit()
        self.emu_exe_edit.setPlaceholderText("Ruta al ejecutable del emulador (.exe)")
        emu_browse = QPushButton("Examinar")
        emu_browse.clicked.connect(self._browse_emu_exe)
        exe_row.addWidget(self.emu_exe_edit, 1)
        exe_row.addWidget(emu_browse)
        form.addRow("Ejecutable:", exe_row)

        self.emu_args_edit = QLineEdit()
        self.emu_args_edit.setPlaceholderText('"{rom}"')
        form.addRow("Argumentos:", self.emu_args_edit)

        self.emu_ext_edit = QLineEdit()
        self.emu_ext_edit.setPlaceholderText(".iso, .chd, .cso")
        form.addRow("Extensiones ROM:", self.emu_ext_edit)
        form_wrap.addLayout(form)

        form_wrap.addWidget(QLabel("Carpetas de ROMs:"))
        self.emu_roms_list = QListWidget()
        form_wrap.addWidget(self.emu_roms_list, 1)

        rom_btns = QHBoxLayout()
        add_rom = QPushButton("+ Carpeta ROM")
        add_rom.clicked.connect(self._add_rom_dir)
        rm_rom = QPushButton("Quitar")
        rm_rom.clicked.connect(self._remove_rom_dir)
        import_btn = QPushButton("Importar ROMs ahora")
        import_btn.setObjectName("primary")
        import_btn.clicked.connect(self._import_roms_now)
        rom_btns.addWidget(add_rom)
        rom_btns.addWidget(rm_rom)
        rom_btns.addStretch()
        rom_btns.addWidget(import_btn)
        form_wrap.addLayout(rom_btns)

        layout.addWidget(right, 2)
        self._current_emu_idx = -1
        return tab

    def _refresh_emu_list(self) -> None:
        self.emu_list.blockSignals(True)
        self.emu_list.clear()
        for emu in self.config.get("emulators", []):
            status = "✓" if emu.get("exe_path") and Path(str(emu["exe_path"])).exists() else "○"
            self.emu_list.addItem(f"{status}  {emu['name']}  ({emu.get('system', '')})")
        self.emu_list.blockSignals(False)
        if self.emu_list.count() > 0:
            self.emu_list.setCurrentRow(0)

    def _commit_current_emu(self) -> None:
        emus = self.config.get("emulators", [])
        if 0 <= self._current_emu_idx < len(emus):
            emu = emus[self._current_emu_idx]
            emu["enabled"] = self.emu_enabled_cb.isChecked()
            emu["exe_path"] = self.emu_exe_edit.text().strip()
            emu["args_template"] = self.emu_args_edit.text().strip() or '"{rom}"'
            emu["extensions"] = [
                e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}"
                for e in self.emu_ext_edit.text().split(",")
                if e.strip()
            ]
            emu["rom_dirs"] = [
                self.emu_roms_list.item(i).text() for i in range(self.emu_roms_list.count())
            ]

    def _on_emu_selected(self, row: int) -> None:
        self._commit_current_emu()
        self._current_emu_idx = row
        emus = self.config.get("emulators", [])
        if not (0 <= row < len(emus)):
            return
        emu = emus[row]
        self.emu_enabled_cb.setChecked(bool(emu.get("enabled", True)))
        self.emu_exe_edit.setText(str(emu.get("exe_path") or ""))
        self.emu_args_edit.setText(str(emu.get("args_template") or '"{rom}"'))
        self.emu_ext_edit.setText(", ".join(emu.get("extensions", [])))
        self.emu_roms_list.clear()
        for rdir in emu.get("rom_dirs", []):
            self.emu_roms_list.addItem(str(rdir))

    def _browse_emu_exe(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar ejecutable de emulador", "", "Ejecutables (*.exe);;Todos (*)"
        )
        if path:
            self.emu_exe_edit.setText(path)

    def _add_rom_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de ROMs")
        if folder:
            self.emu_roms_list.addItem(folder)

    def _remove_rom_dir(self) -> None:
        row = self.emu_roms_list.currentRow()
        if row >= 0:
            self.emu_roms_list.takeItem(row)

    def _auto_detect_emus(self) -> None:
        self._commit_current_emu()
        emus = auto_detect_emulators(self.config.get("emulators", []))
        self.config["emulators"] = emus
        save_config(self.config)
        save_emulators_db(emus)
        found = sum(1 for e in emus if e.get("exe_path") and Path(str(e["exe_path"])).exists())
        self._current_emu_idx = -1
        self._refresh_emu_list()
        QMessageBox.information(
            self,
            "Detección de emuladores",
            f"Se encontraron {found} emulador(es) instalado(s) en tu equipo.",
        )

    def _import_roms_now(self) -> None:
        self._commit_current_emu()
        emus = self.config.get("emulators", [])
        if not (0 <= self._current_emu_idx < len(emus)):
            return
        emu = emus[self._current_emu_idx]
        if not emu.get("rom_dirs"):
            QMessageBox.information(self, "Sin carpetas", "Agrega al menos una carpeta de ROMs.")
            return
        roms = scan_roms_for_emulator(emu)
        for rom in roms:
            if not rom.get("cover_path"):
                rom["cover_path"] = generate_fallback_cover(rom["name"], rom["platform"], config=self.config)
            upsert_game(rom)
        self.library_changed.emit()
        QMessageBox.information(
            self, "Importación completada", f"Se importaron {len(roms)} ROM(s) para {emu['name']}."
        )

    # --- TAB 3: Apariencia y caché ---
    def _build_appearance_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(16)

        self.theme_combo = QComboBox()
        for theme_id, data in THEMES.items():
            self.theme_combo.addItem(data["label"], theme_id)
        form.addRow("Tema visual:", self.theme_combo)

        img_row = QHBoxLayout()
        self.images_dir_edit = QLineEdit()
        browse_img = QPushButton("Elegir carpeta")
        browse_img.clicked.connect(self._browse_images_dir)
        img_row.addWidget(self.images_dir_edit, 1)
        img_row.addWidget(browse_img)
        form.addRow("Directorio de imágenes:", img_row)

        self.online_meta_cb = QCheckBox("Descargar portadas y metadatos oficiales de Steam al escanear")
        form.addRow("", self.online_meta_cb)

        self.minimize_cb = QCheckBox("Minimizar ALDEVX GAMEVERSE al iniciar un videojuego")
        form.addRow("", self.minimize_cb)

        self.confirm_del_cb = QCheckBox("Pedir confirmación antes de quitar un juego de la biblioteca")
        form.addRow("", self.confirm_del_cb)

        return tab

    def _browse_images_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar directorio de caché de imágenes")
        if folder:
            self.images_dir_edit.setText(folder)

    # --- TAB 4: Base de datos y logs ---
    def _build_db_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        layout.addWidget(QLabel("Historial reciente de escaneos:"))
        self.logs_table = QTableWidget(0, 5)
        self.logs_table.setHorizontalHeaderLabels(["Fecha", "Estado", "Encontrados", "Procesados", "Resumen"])
        self.logs_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.logs_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.logs_table, 1)

        btns = QHBoxLayout()
        export_btn = QPushButton("Exportar biblioteca (.json)")
        export_btn.clicked.connect(self._export_json)
        open_logs_btn = QPushButton("Abrir carpeta de logs")
        open_logs_btn.clicked.connect(self._open_logs_dir)
        refresh_logs_btn = QPushButton("Actualizar historial")
        refresh_logs_btn.clicked.connect(self.refresh_logs)
        clear_btn = QPushButton("Vaciar biblioteca")
        clear_btn.setObjectName("danger")
        clear_btn.clicked.connect(self._clear_db)
        btns.addWidget(export_btn)
        btns.addWidget(open_logs_btn)
        btns.addWidget(refresh_logs_btn)
        btns.addStretch()
        btns.addWidget(clear_btn)
        layout.addLayout(btns)
        return tab

    def refresh_logs(self) -> None:
        logs = get_scan_logs(15)
        self.logs_table.setRowCount(len(logs))
        for r, entry in enumerate(logs):
            self.logs_table.setItem(r, 0, QTableWidgetItem(str(entry.get("started_at", ""))))
            self.logs_table.setItem(r, 1, QTableWidgetItem(str(entry.get("status", ""))))
            self.logs_table.setItem(r, 2, QTableWidgetItem(str(entry.get("total_found", 0))))
            self.logs_table.setItem(r, 3, QTableWidgetItem(str(entry.get("total_added", 0))))
            self.logs_table.setItem(r, 4, QTableWidgetItem(str(entry.get("summary", ""))))

    def _export_json(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(
            self, "Exportar biblioteca", "aldevx_biblioteca.json", "JSON (*.json)"
        )
        if not dest:
            return
        count = export_library_json(Path(dest))
        QMessageBox.information(self, "Exportación exitosa", f"Se exportaron {count} juego(s) a:\n{dest}")

    def _open_logs_dir(self) -> None:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(LOGS_DIR))  # type: ignore[attr-defined]

    def _clear_db(self) -> None:
        ans = QMessageBox.question(
            self,
            "Confirmar vaciado",
            "¿Seguro que deseas eliminar todas las entradas de la biblioteca?\n"
            "Los archivos originales de tus videojuegos NO serán modificados ni borrados.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            clear_games()
            self.library_changed.emit()
            QMessageBox.information(self, "Biblioteca vaciada", "Todas las entradas fueron eliminadas.")

    # --- Carga / guardado ---
    def load_from_config(self, config: dict[str, Any]) -> None:
        self.config = config
        raw_drives = config.get("scan_drives")
        selected_drives = set(available_drives() if raw_drives is None else raw_drives)
        for drive, cb in self._drive_checks.items():
            cb.setChecked(drive in selected_drives)

        dets = config.get("detectors", {})
        for key, cb in self._detector_checks.items():
            cb.setChecked(bool(dets.get(key, True)))

        self.depth_spin.setValue(int(config.get("max_scan_depth", 4)))
        self.common_cb.setChecked(bool(config.get("scan_common_folders", True)))

        self.roots_list.clear()
        for r in config.get("scan_roots", []):
            self.roots_list.addItem(str(r))

        tidx = self.theme_combo.findData(config.get("theme", "cian_neon"))
        if tidx >= 0:
            self.theme_combo.setCurrentIndex(tidx)

        self.images_dir_edit.setText(str(config.get("images_dir", "")))
        self.online_meta_cb.setChecked(bool(config.get("fetch_online_metadata", True)))
        self.minimize_cb.setChecked(bool(config.get("minimize_on_launch", False)))
        self.confirm_del_cb.setChecked(bool(config.get("confirm_before_delete", True)))

        self._current_emu_idx = -1
        self._refresh_emu_list()
        self.refresh_logs()

    def save_all(self) -> None:
        self._commit_current_emu()
        self.config["scan_drives"] = [d for d, cb in self._drive_checks.items() if cb.isChecked()]
        self.config["detectors"] = {k: cb.isChecked() for k, cb in self._detector_checks.items()}
        self.config["max_scan_depth"] = self.depth_spin.value()
        self.config["scan_common_folders"] = self.common_cb.isChecked()
        self.config["scan_roots"] = [
            self.roots_list.item(i).text() for i in range(self.roots_list.count())
        ]
        new_theme = str(self.theme_combo.currentData() or "cian_neon")
        old_theme = self.config.get("theme")
        self.config["theme"] = new_theme
        self.config["images_dir"] = self.images_dir_edit.text().strip()
        self.config["fetch_online_metadata"] = self.online_meta_cb.isChecked()
        self.config["minimize_on_launch"] = self.minimize_cb.isChecked()
        self.config["confirm_before_delete"] = self.confirm_del_cb.isChecked()

        save_config(self.config)
        save_emulators_db(self.config.get("emulators", []))
        self.config_changed.emit(self.config)
        if new_theme != old_theme:
            self.theme_changed.emit(new_theme)
        QMessageBox.information(self, "Configuración guardada", "Tus cambios han sido aplicados y guardados.")
