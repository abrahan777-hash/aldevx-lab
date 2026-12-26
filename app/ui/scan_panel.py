"""Diálogo de escaneo inteligente en segundo plano con progreso, log y cancelación."""

from __future__ import annotations

import threading
from typing import Any

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.scanner import scan_all


class ScanWorker(QThread):
    progress = Signal(int, str)
    finished_scan = Signal(dict)

    def __init__(self, config: dict[str, Any] | None = None):
        super().__init__()
        self.config = config
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        result = scan_all(
            config=self.config,
            progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
            cancel_check=self._cancel_event.is_set,
        )
        self.finished_scan.emit(result)


class ScanDialog(QDialog):
    """Ventana modal no bloqueante que muestra el progreso real del escaneo."""

    scan_completed = Signal(dict)

    def __init__(self, config: dict[str, Any] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Escaneando videojuegos instalados")
        self.setMinimumSize(580, 380)
        self.worker = ScanWorker(config=config)
        self._build()
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_scan.connect(self._on_finished)
        self.worker.start()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Escaneo inteligente de tu PC")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.status_lbl = QLabel("Preparando detectores de Steam, Epic, Xbox, Emuladores y discos...")
        self.status_lbl.setObjectName("muted")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        layout.addWidget(self.bar)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box, 1)

        row = QHBoxLayout()
        row.addStretch()
        self.cancel_btn = QPushButton("Cancelar escaneo")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.clicked.connect(self._cancel)
        row.addWidget(self.cancel_btn)

        self.close_btn = QPushButton("Cerrar")
        self.close_btn.setObjectName("primary")
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        row.addWidget(self.close_btn)
        layout.addLayout(row)

    def _on_progress(self, pct: int, message: str) -> None:
        self.bar.setValue(pct)
        self.status_lbl.setText(message)
        self.log_box.appendPlainText(message)

    def _cancel(self) -> None:
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setText("Cancelando...")
        self.worker.cancel()

    def _on_finished(self, result: dict[str, Any]) -> None:
        self.bar.setValue(100)
        self.cancel_btn.setEnabled(False)
        self.close_btn.setEnabled(True)
        status = result.get("status", "completado")
        summary = result.get("summary", "")
        self.status_lbl.setText(
            f"Escaneo {status}: {result.get('added', 0)} juego(s) procesado(s). ({summary})"
        )
        self.log_box.appendPlainText(f"\n--- Resumen: {summary} ---")
        self.scan_completed.emit(result)

    def closeEvent(self, event) -> None:
        if self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(2000)
        super().closeEvent(event)
