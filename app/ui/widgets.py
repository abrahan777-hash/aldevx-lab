"""Componentes visuales ultra premium: GameCard animada, HeroBanner, StatCard y Grid adaptable."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.cleanup_manager import format_size
from app.ui.icons import get_icon, render_svg_pixmap

PLATFORM_BADGE_COLORS: dict[str, str] = {
    "Steam": "#00d4ff",
    "Epic Games": "#a5b4fc",
    "Xbox / Microsoft Store": "#10b981",
    "Ubisoft Connect": "#38bdf8",
    "EA App": "#f43f5e",
    "Battle.net": "#0ea5e9",
    "Rockstar Games": "#fbbf24",
    "GOG Galaxy": "#c084fc",
    "BlueStacks / Android": "#2dd4bf",
    "Emulador": "#a78bfa",
    "PC / Detectado": "#38bdf8",
    "PC / Manual": "#38bdf8",
}


def _rounded_cover_pixmap(path: str | None, width: int, height: int, radius: int = 12) -> QPixmap:
    result = QPixmap(width, height)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(clip)

    if path and Path(path).exists():
        src = QPixmap(path)
        if not src.isNull():
            scaled = src.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (width - scaled.width()) // 2
            y = (height - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

            # Viñeta sutil inferior para integrar con la base de la tarjeta
            vignette = QLinearGradient(0, height * 0.62, 0, height)
            vignette.setColorAt(0.0, QColor(5, 7, 13, 0))
            vignette.setColorAt(1.0, QColor(5, 7, 13, 185))
            painter.fillRect(QRectF(0, height * 0.62, width, height * 0.38), vignette)

            # Borde interno sutil de 1px
            painter.setPen(QPen(QColor(255, 255, 255, 24), 1))
            painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), radius, radius)
            painter.end()
            return result

    grad = QLinearGradient(0, 0, width, height)
    grad.setColorAt(0.0, QColor("#0d1629"))
    grad.setColorAt(1.0, QColor("#152442"))
    painter.fillRect(0, 0, width, height, grad)
    painter.setPen(QPen(QColor(0, 212, 255, 55), 1.5))
    painter.drawRoundedRect(QRectF(14, 14, width - 28, height - 28), 10, 10)
    painter.setPen(QColor("#38bdf8"))
    painter.setFont(QFont("Segoe UI", 13, QFont.Bold))
    painter.drawText(QRectF(0, 0, width, height), Qt.AlignCenter, "GAMEVERSE")
    painter.end()
    return result


class StatCard(QFrame):
    """Panel de estadística premium con icono SVG, etiqueta y métrica destacada."""

    def __init__(
        self,
        label_text: str,
        value_text: str,
        icon_name: str,
        accent: str = "#00d4ff",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("glassPanel")
        self.accent = accent
        self.icon_name = icon_name
        self.setMinimumHeight(74)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(12)

        self.icon_box = QLabel()
        self.icon_box.setFixedSize(40, 40)
        self.icon_box.setAlignment(Qt.AlignCenter)
        self.icon_box.setStyleSheet(
            f"background: rgba(0, 212, 255, 0.10); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 11px;"
        )
        self.icon_box.setPixmap(render_svg_pixmap(icon_name, color=accent, size=19))
        row.addWidget(self.icon_box)

        col = QVBoxLayout()
        col.setSpacing(2)
        k = QLabel(label_text)
        k.setStyleSheet(
            "font-size: 9px; font-weight: 800; letter-spacing: 1.3px; color: #7c8ea8; background: transparent;"
        )
        self.value_lbl = QLabel(value_text)
        self.value_lbl.setStyleSheet(
            "font-size: 19px; font-weight: 800; color: #f8fafc; background: transparent;"
        )
        col.addWidget(k)
        col.addWidget(self.value_lbl)
        row.addLayout(col, 1)

    def set_value(self, text: str) -> None:
        self.value_lbl.setText(text)

    def set_accent(self, accent: str) -> None:
        self.accent = accent
        self.icon_box.setPixmap(render_svg_pixmap(self.icon_name, color=accent, size=19))


class GameCard(QFrame):
    """Tarjeta premium de videojuego con elevación e iluminación exterior animadas."""

    play_requested = Signal(dict)
    details_requested = Signal(dict)
    favorite_requested = Signal(dict)
    uninstall_requested = Signal(dict)
    refresh_art_requested = Signal(dict)
    change_art_requested = Signal(dict)

    CARD_WIDTH = 224
    COVER_HEIGHT = 282

    def __init__(self, game: dict[str, Any], accent: str = "#00d4ff", parent: QWidget | None = None):
        super().__init__(parent)
        self.game = game
        self.accent = accent
        self.setObjectName("card")
        self.setFixedSize(self.CARD_WIDTH, self.COVER_HEIGHT + 114)
        self.setCursor(QCursor(Qt.PointingHandCursor))

        glow_color = QColor(accent)
        glow_color.setAlpha(115)
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(10)
        self._shadow.setOffset(0, 4)
        self._shadow.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(self._shadow)

        self._blur_anim = QPropertyAnimation(self._shadow, b"blurRadius", self)
        self._blur_anim.setDuration(180)
        self._blur_anim.setEasingCurve(QEasingCurve.OutCubic)

        self._offset_anim = QPropertyAnimation(self._shadow, b"offset", self)
        self._offset_anim.setDuration(180)
        self._offset_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._glow_color = glow_color

        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 9, 9, 10)
        layout.setSpacing(7)

        cover_w = self.CARD_WIDTH - 18
        cover_lbl = QLabel()
        cover_lbl.setFixedSize(cover_w, self.COVER_HEIGHT)
        cover_lbl.setPixmap(
            _rounded_cover_pixmap(self.game.get("cover_path"), cover_w, self.COVER_HEIGHT, radius=12)
        )
        cover_lbl.setAlignment(Qt.AlignCenter)

        overlay = QHBoxLayout(cover_lbl)
        overlay.setContentsMargins(8, 8, 8, 8)
        overlay.setAlignment(Qt.AlignTop)

        plat = str(self.game.get("platform") or "PC")
        badge_color = PLATFORM_BADGE_COLORS.get(plat, self.accent)
        short_plat = (
            plat.replace(" / Microsoft Store", "")
            .replace(" / Detectado", "")
            .replace(" / Manual", "")
            .replace("BlueStacks / Android", "ANDROID")
            .replace("Ubisoft Connect", "UBISOFT")
            .replace("Rockstar Games", "ROCKSTAR")
            .replace("GOG Galaxy", "GOG")
        )
        badge = QLabel(short_plat.upper())
        badge.setStyleSheet(
            f"background: rgba(5, 7, 13, 0.78); color: {badge_color}; "
            f"border: 1px solid rgba(255, 255, 255, 0.16); border-radius: 7px; "
            "padding: 3px 8px; font-size: 9px; font-weight: 800; letter-spacing: 0.7px;"
        )
        overlay.addWidget(badge)
        overlay.addStretch()

        fav_btn = QPushButton()
        fav_btn.setObjectName("iconBtn")
        fav_btn.setFixedSize(28, 28)
        is_fav = bool(self.game.get("is_favorite"))
        fav_btn.setIcon(
            get_icon("star_filled" if is_fav else "star", color="#fbbf24" if is_fav else "#e2e8f0", size=13)
        )
        fav_btn.setIconSize(QSize(13, 13))
        fav_btn.setToolTip("Marcar o quitar favorito")
        fav_btn.clicked.connect(lambda: self.favorite_requested.emit(self.game))
        overlay.addWidget(fav_btn)

        more_btn = QPushButton()
        more_btn.setObjectName("iconBtn")
        more_btn.setFixedSize(28, 28)
        more_btn.setIcon(get_icon("more", color="#e2e8f0", size=13))
        more_btn.setIconSize(QSize(13, 13))
        more_btn.setToolTip("Más opciones")
        more_btn.clicked.connect(self._open_menu)
        overlay.addWidget(more_btn)

        layout.addWidget(cover_lbl)

        title = QLabel(str(self.game.get("name") or "Sin nombre"))
        title.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #f8fafc; background: transparent; padding-left: 2px;"
        )
        metrics = title.fontMetrics()
        title.setText(metrics.elidedText(title.text(), Qt.ElideRight, cover_w - 6))
        layout.addWidget(title)

        installed = bool(self.game.get("is_installed", 1))
        status_color = "#10b981" if installed else "#f59e0b"
        size_val = self.game.get("size_bytes")
        size_part = f" · {format_size(int(size_val))}" if size_val and int(size_val) > 0 else ""
        sub = QLabel(
            f"<span style='color:{status_color}'>●</span> {short_plat}{size_part}"
        )
        sub.setTextFormat(Qt.RichText)
        sub.setStyleSheet(
            "font-size: 11px; color: #7c8ea8; background: transparent; padding-left: 2px;"
        )
        layout.addWidget(sub)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 2, 0, 0)
        btn_row.setSpacing(6)

        play_btn = QPushButton("  JUGAR")
        play_btn.setObjectName("primary")
        play_btn.setIcon(get_icon("play", color="#031018", size=11))
        play_btn.setIconSize(QSize(11, 11))
        play_btn.setFixedHeight(30)
        play_btn.setStyleSheet(
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {self.accent}, stop:1 #2563eb); "
            "color: #031018; border: none; border-radius: 9px; font-size: 11px; font-weight: 800; padding: 0 10px;"
        )
        play_btn.clicked.connect(lambda: self.play_requested.emit(self.game))
        btn_row.addWidget(play_btn, 1)

        uninst_btn = QPushButton()
        uninst_btn.setIcon(get_icon("trash", color="#f43f5e", size=13))
        uninst_btn.setIconSize(QSize(13, 13))
        uninst_btn.setFixedSize(32, 30)
        uninst_btn.setToolTip("Desinstalar de forma segura")
        uninst_btn.setStyleSheet(
            "background-color: rgba(244, 63, 94, 0.10); border: 1px solid rgba(244, 63, 94, 0.35); "
            "border-radius: 9px; padding: 0;"
        )
        uninst_btn.clicked.connect(lambda: self.uninstall_requested.emit(self.game))
        btn_row.addWidget(uninst_btn)

        layout.addLayout(btn_row)

    def _open_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Ver ficha detallada", lambda: self.details_requested.emit(self.game))
        menu.addAction("Actualizar carátula y metadatos", lambda: self.refresh_art_requested.emit(self.game))
        menu.addAction("Cambiar carátula manualmente", lambda: self.change_art_requested.emit(self.game))
        menu.addSeparator()
        menu.addAction("Desinstalar...", lambda: self.uninstall_requested.emit(self.game))
        menu.exec(QCursor.pos())

    def enterEvent(self, event) -> None:
        self._shadow.setColor(self._glow_color)
        self._blur_anim.stop()
        self._blur_anim.setEndValue(28)
        self._blur_anim.start()
        self._offset_anim.stop()
        self._offset_anim.setEndValue(QPointF(0, -1))
        self._offset_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._shadow.setColor(QColor(0, 0, 0, 140))
        self._blur_anim.stop()
        self._blur_anim.setEndValue(10)
        self._blur_anim.start()
        self._offset_anim.stop()
        self._offset_anim.setEndValue(QPointF(0, 4))
        self._offset_anim.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.details_requested.emit(self.game)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.play_requested.emit(self.game)
        super().mouseDoubleClickEvent(event)


class HeroBanner(QFrame):
    """Banner panorámico cinematográfico del juego destacado."""

    play_requested = Signal(dict)
    details_requested = Signal(dict)
    scan_requested = Signal()

    def __init__(self, accent: str = "#00d4ff", parent: QWidget | None = None):
        super().__init__(parent)
        self.accent = accent
        self.current_game: dict[str, Any] | None = None
        self._bg_pixmap: QPixmap | None = None
        self.setObjectName("heroBanner")
        self.setFixedHeight(276)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 165))
        self.setGraphicsEffect(shadow)

        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(38, 30, 38, 30)
        layout.setSpacing(10)

        self.kicker = QLabel("JUEGO DESTACADO")
        self.kicker.setStyleSheet(
            f"color: {self.accent}; font-size: 11px; font-weight: 800; letter-spacing: 2.2px; background: transparent;"
        )
        layout.addWidget(self.kicker)

        self.title_lbl = QLabel("Bienvenido a ALDEVX GAMEVERSE")
        self.title_lbl.setStyleSheet(
            "color: #ffffff; font-size: 33px; font-weight: 800; background: transparent;"
        )
        self.title_lbl.setWordWrap(True)
        layout.addWidget(self.title_lbl)

        self.meta_lbl = QLabel(
            "Escanea tu PC para descubrir todos tus juegos instalados."
        )
        self.meta_lbl.setStyleSheet(
            "color: #cbd5e1; font-size: 13px; background: transparent; line-height: 1.45;"
        )
        self.meta_lbl.setWordWrap(True)
        self.meta_lbl.setMaximumWidth(620)
        layout.addWidget(self.meta_lbl)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.play_btn = QPushButton("  JUGAR AHORA")
        self.play_btn.setObjectName("primary")
        self.play_btn.setIcon(get_icon("play", color="#031018", size=14))
        self.play_btn.setIconSize(QSize(14, 14))
        self.play_btn.setMinimumHeight(44)
        self.play_btn.setMinimumWidth(175)
        self.play_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.play_btn.clicked.connect(self._on_primary_clicked)
        btn_row.addWidget(self.play_btn)

        self.details_btn = QPushButton("VER DETALLES")
        self.details_btn.setMinimumHeight(44)
        self.details_btn.setMinimumWidth(135)
        self.details_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.details_btn.setStyleSheet(
            "background-color: rgba(13, 20, 36, 0.72); border: 1px solid rgba(255, 255, 255, 0.22); "
            "border-radius: 12px; color: #f8fafc; font-weight: 700; letter-spacing: 0.6px;"
        )
        self.details_btn.clicked.connect(self._on_details_clicked)
        btn_row.addWidget(self.details_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

    def set_game(self, game: dict[str, Any] | None) -> None:
        self.current_game = game
        if not game:
            self._bg_pixmap = None
            self.kicker.setText("ALDEVX GAMEVERSE")
            self.title_lbl.setText("PLAY EVERYTHING. ONE PLACE.")
            self.meta_lbl.setText(
                "Escanea tu PC para reunir todos tus juegos de Steam, Epic, Xbox, Ubisoft, EA, "
                "Battle.net, Rockstar, GOG, BlueStacks 10 y Emuladores."
            )
            self.play_btn.setText("  DETECTAR JUEGOS")
            self.play_btn.setIcon(get_icon("scan", color="#031018", size=14))
            self.details_btn.hide()
            self.update()
            return

        plat = str(game.get("platform") or "PC")
        kicker_parts = ["DESTACADO", plat.upper()]
        if game.get("release_year"):
            kicker_parts.append(str(game["release_year"]))
        self.kicker.setText("  ·  ".join(kicker_parts))
        self.title_lbl.setText(str(game.get("name") or "Sin nombre"))

        desc = str(game.get("description") or "").strip()
        if not desc:
            genre = game.get("genre")
            desc = f"Género: {genre}. " if genre else ""
            desc += f"Listo para jugar desde {plat}."
        if len(desc) > 210:
            desc = desc[:207].rstrip() + "..."
        self.meta_lbl.setText(desc)

        self.play_btn.setText("  JUGAR AHORA")
        self.play_btn.setIcon(get_icon("play", color="#031018", size=14))
        self.details_btn.show()

        art_path = game.get("hero_path") or game.get("cover_path")
        if art_path and Path(str(art_path)).exists():
            pm = QPixmap(str(art_path))
            self._bg_pixmap = pm if not pm.isNull() else None
        else:
            self._bg_pixmap = None
        self.update()

    def _on_primary_clicked(self) -> None:
        if self.current_game:
            self.play_requested.emit(self.current_game)
        else:
            self.scan_requested.emit()

    def _on_details_clicked(self) -> None:
        if self.current_game:
            self.details_requested.emit(self.current_game)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 20, 20)
        painter.setClipPath(clip)

        base = QLinearGradient(0, 0, self.width(), self.height())
        base.setColorAt(0.0, QColor("#081020"))
        base.setColorAt(0.55, QColor("#0e1a32"))
        base.setColorAt(1.0, QColor("#081424"))
        painter.fillRect(rect, base)

        if self._bg_pixmap is not None:
            scaled = self._bg_pixmap.scaled(
                self.width(), self.height(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.setOpacity(0.62)
            painter.drawPixmap(x, y, scaled)
            painter.setOpacity(1.0)

        scrim = QLinearGradient(0, 0, self.width(), 0)
        scrim.setColorAt(0.0, QColor(5, 7, 13, 245))
        scrim.setColorAt(0.48, QColor(5, 7, 13, 198))
        scrim.setColorAt(1.0, QColor(5, 7, 13, 55))
        painter.fillRect(rect, scrim)

        # Iluminación superior sutil tipo vidrio
        top_glow = QLinearGradient(0, 0, self.width(), 0)
        c_acc = QColor(self.accent)
        c_acc.setAlpha(150)
        c_zero = QColor(self.accent)
        c_zero.setAlpha(0)
        top_glow.setColorAt(0.0, c_zero)
        top_glow.setColorAt(0.35, c_acc)
        top_glow.setColorAt(1.0, c_zero)
        painter.setPen(QPen(top_glow, 2))
        painter.drawLine(QPointF(24, 1), QPointF(self.width() - 24, 1))

        painter.setClipping(False)
        painter.setPen(QPen(QColor(148, 163, 184, 48), 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 20, 20)
        painter.end()


class GameGridWidget(QWidget):
    """Cuadrícula adaptable con transición suave de aparición."""

    play_requested = Signal(dict)
    details_requested = Signal(dict)
    favorite_requested = Signal(dict)
    uninstall_requested = Signal(dict)
    refresh_art_requested = Signal(dict)
    change_art_requested = Signal(dict)

    def __init__(self, accent: str = "#00d4ff", parent: QWidget | None = None):
        super().__init__(parent)
        self.accent = accent
        self._games: list[dict[str, Any]] = []
        self._cards: list[GameCard] = []
        self._last_cols = 0

        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 4, 4, 18)
        self._grid.setHorizontalSpacing(18)
        self._grid.setVerticalSpacing(20)
        self._grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)

    def set_games(self, games: list[dict[str, Any]], accent: str | None = None) -> None:
        if accent:
            self.accent = accent
        self._games = games
        self._rebuild_cards()
        self.update()

    def _rebuild_cards(self) -> None:
        for card in self._cards:
            self._grid.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._games:
            empty = QLabel("No hay videojuegos que coincidan con esta vista o filtro.")
            empty.setObjectName("muted")
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(140)
            self._grid.addWidget(empty, 0, 0)
            return

        for game in self._games:
            card = GameCard(game, accent=self.accent, parent=self)
            card.play_requested.connect(self.play_requested.emit)
            card.details_requested.connect(self.details_requested.emit)
            card.favorite_requested.connect(self.favorite_requested.emit)
            card.uninstall_requested.connect(self.uninstall_requested.emit)
            card.refresh_art_requested.connect(self.refresh_art_requested.emit)
            card.change_art_requested.connect(self.change_art_requested.emit)
            self._cards.append(card)

        self._relayout(force=True)

    def _relayout(self, force: bool = False) -> None:
        if not self._cards:
            return
        avail = max(self.width(), GameCard.CARD_WIDTH + 24)
        cols = max(1, avail // (GameCard.CARD_WIDTH + 18))
        if cols == self._last_cols and not force:
            return
        self._last_cols = cols

        for idx, card in enumerate(self._cards):
            row, col = divmod(idx, cols)
            self._grid.addWidget(card, row, col)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout()
