"""Diálogo guiado de desinstalación profunda, verificación real y limpieza segura."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.cleanup_manager import CleanupCandidate, format_size
from app.uninstall_manager import (
    build_uninstall_plan,
    cleanup_selected_residuals,
    finalize_uninstall,
    start_official_uninstall,
    verify_uninstall,
)
from app.uninstallers import UninstallVerification


class UninstallDialog(QDialog):
    """Flujo paso a paso: 1) Desinstalar oficial, 2) Verificar y medir espacio, 3) Limpiar residuos."""

    uninstalled = Signal(dict)

    def __init__(self, game: dict[str, Any], config: dict[str, Any] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.game = game
        self.config = config
        self.plan = build_uninstall_plan(game)
        self._verification: UninstallVerification | None = None
        self._cleanup_result: dict[str, Any] | None = None
        self._residual_checks: list[tuple[QCheckBox, CleanupCandidate]] = []

        self.setWindowTitle(f"Desinstalar — {game.get('name', 'Videojuego')}")
        self.setMinimumSize(690, 580)
        self._build()
        self._populate_residuals(self.plan.residuals)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(12)

        title = QLabel(f"Desinstalación profunda: {self.game.get('name', 'Videojuego')}")
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        # Panel de identificación y tamaño inicial
        info_card = QFrame()
        info_card.setObjectName("glassPanel")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(16, 14, 16, 14)
        info_layout.setSpacing(6)

        size_text = (
            format_size(self.plan.estimated_bytes)
            if self.plan.estimated_bytes > 0
            else "Administrado por la plataforma"
        )
        details_html = (
            f"<b>Plataforma:</b> {self.plan.platform}  ·  <b>{self.plan.identifier_display}</b><br>"
            f"<b>Ubicación:</b> {self.plan.install_path}<br>"
            f"<b>Tamaño estimado antes de desinstalar:</b> {size_text}<br>"
            f"<b>Método oficial:</b> {self.plan.method_label}"
        )
        details_lbl = QLabel(details_html)
        details_lbl.setWordWrap(True)
        details_lbl.setTextFormat(Qt.RichText)
        info_layout.addWidget(details_lbl)

        desc_lbl = QLabel(self.plan.method_description)
        desc_lbl.setObjectName("muted")
        desc_lbl.setWordWrap(True)
        info_layout.addWidget(desc_lbl)
        root.addWidget(info_card)

        # Paso 1 & 2: Desinstalación oficial + Verificación
        step_row = QHBoxLayout()
        step_row.setSpacing(10)

        self.start_btn = QPushButton("1. Iniciar desinstalación oficial")
        self.start_btn.setObjectName("danger")
        self.start_btn.clicked.connect(self._on_start_official)
        step_row.addWidget(self.start_btn, 1)

        self.verify_btn = QPushButton("2. Verificar eliminación y espacio liberado")
        self.verify_btn.setObjectName("primary")
        self.verify_btn.clicked.connect(self._on_verify)
        step_row.addWidget(self.verify_btn, 1)
        root.addLayout(step_row)

        # Resultado de verificación
        self.status_box = QLabel(
            "Estado: pendiente de desinstalar. Pulsa el paso 1 para abrir el desinstalador oficial "
            "de la plataforma y luego el paso 2 para comprobar el resultado real."
        )
        self.status_box.setWordWrap(True)
        self.status_box.setStyleSheet(
            "background: #101624; border: 1px solid #1f2c44; border-radius: 10px; "
            "padding: 10px 14px; color: #cbd5e1; font-size: 12px;"
        )
        root.addWidget(self.status_box)

        # Paso 3: Residuos exclusivos verificados
        res_title = QLabel("3. Residuos exclusivos detectados (opcional y seguro)")
        res_title.setStyleSheet("font-weight: 700; font-size: 13px;")
        root.addWidget(res_title)

        warn_lbl = QLabel(
            "Solo se listan rutas exclusivas de este juego (nunca WindowsApps, SteamLibrary ni otros juegos). "
            "Las partidas guardadas y configuraciones aparecen marcadas y desactivadas por defecto."
        )
        warn_lbl.setStyleSheet("color: #f59e0b; font-size: 11px;")
        warn_lbl.setWordWrap(True)
        root.addWidget(warn_lbl)

        self.res_list = QListWidget()
        root.addWidget(self.res_list, 1)

        clean_row = QHBoxLayout()
        clean_row.addStretch()
        self.clean_btn = QPushButton("Limpiar residuos seleccionados")
        self.clean_btn.setObjectName("danger")
        self.clean_btn.clicked.connect(self._on_clean_residuals)
        clean_row.addWidget(self.clean_btn)
        root.addLayout(clean_row)

        self.remove_entry_cb = QCheckBox(
            "Quitar este videojuego de la biblioteca de ALDEVX GAMEVERSE al finalizar"
        )
        self.remove_entry_cb.setChecked(True)
        root.addWidget(self.remove_entry_cb)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cerrar")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        self.finish_btn = QPushButton("Finalizar y actualizar biblioteca")
        self.finish_btn.setObjectName("primary")
        self.finish_btn.clicked.connect(self._on_finalize)
        btns.addWidget(self.finish_btn)
        root.addLayout(btns)

    def _populate_residuals(self, residuals: list[CleanupCandidate]) -> None:
        self.res_list.clear()
        self._residual_checks.clear()
        if not residuals:
            self.res_list.addItem("No se detectaron residuos exclusivos seguros para limpiar.")
            self.clean_btn.setEnabled(False)
            return

        self.clean_btn.setEnabled(True)
        for cand in residuals:
            tag = "PARTIDAS / CONFIG ⚠" if cand.is_savegame else cand.category.upper()
            cb = QCheckBox(f"[{tag}]  {cand.path}  ({format_size(cand.size_bytes)})")
            cb.setChecked(cand.selected_by_default)
            if cand.is_savegame:
                cb.setStyleSheet("color: #fbbf24;")
            item = QListWidgetItem(self.res_list)
            item.setSizeHint(cb.sizeHint())
            self.res_list.addItem(item)
            self.res_list.setItemWidget(item, cb)
            self._residual_checks.append((cb, cand))

    def _on_start_official(self) -> None:
        ok, msg = start_official_uninstall(self.plan, config=self.config)
        color = "#10b981" if ok else "#f43f5e"
        self.status_box.setStyleSheet(
            f"background: #101624; border: 1px solid {color}; border-radius: 10px; "
            f"padding: 10px 14px; color: #f1f5f9; font-size: 12px;"
        )
        self.status_box.setText(msg)

    def _on_verify(self) -> None:
        self._verification = verify_uninstall(self.plan, config=self.config)
        v = self._verification
        color = "#10b981" if v.removed_completely else "#f59e0b"
        freed_str = format_size(v.bytes_freed)
        notes_html = "<br>".join(v.notes)
        self.status_box.setStyleSheet(
            f"background: #101624; border: 1px solid {color}; border-radius: 10px; "
            f"padding: 10px 14px; color: #f1f5f9; font-size: 12px;"
        )
        self.status_box.setTextFormat(Qt.RichText)
        self.status_box.setText(
            f"<b>{v.status_label}</b><br>"
            f"Espacio liberado verificado: <b>{freed_str}</b>"
            f"{'<br>' + notes_html if notes_html else ''}"
        )
        self._populate_residuals(v.residuals)

    def _on_clean_residuals(self) -> None:
        selected = [cand for cb, cand in self._residual_checks if cb.isChecked()]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Marca al menos una ruta para limpiar.")
            return

        has_saves = any(c.is_savegame for c in selected)
        msg = f"¿Confirmas eliminar permanentemente {len(selected)} ruta(s) exclusiva(s) seleccionada(s)?"
        if has_saves:
            msg += "\n\nADVERTENCIA: incluiste PARTIDAS GUARDADAS / CONFIGURACIONES. No se podrá deshacer."
        ans = QMessageBox.question(self, "Confirmar limpieza de residuos", msg, QMessageBox.Yes | QMessageBox.No)
        if ans != QMessageBox.Yes:
            return

        result = cleanup_selected_residuals([c.path for c in selected])
        self._cleanup_result = result
        QMessageBox.information(
            self,
            "Resultado de limpieza",
            f"Eliminadas: {len(result['deleted'])}\n"
            f"Omitidas por seguridad: {len(result['skipped'])}\n"
            f"Errores: {len(result['errors'])}\n"
            f"Espacio liberado adicional: {format_size(result['freed_bytes'])}",
        )
        self._on_verify()

    def _on_finalize(self) -> None:
        remove_entry = self.remove_entry_cb.isChecked()
        if remove_entry and self._verification and not self._verification.removed_completely:
            ans = QMessageBox.question(
                self,
                "Juego aún presente",
                "La verificación indica que el juego aún no ha sido eliminado completamente.\n"
                "¿Aún deseas quitarlo de la biblioteca de ALDEVX GAMEVERSE?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                remove_entry = False

        final = finalize_uninstall(
            self.plan,
            verification=self._verification,
            cleanup_result=self._cleanup_result,
            remove_from_library=remove_entry,
        )
        self.uninstalled.emit(final)
        QMessageBox.information(
            self,
            "Resumen final",
            f"{chr(10).join(final['messages'])}\n\n"
            f"Espacio total liberado registrado: {format_size(final['freed_bytes'])}",
        )
        self.accept()
