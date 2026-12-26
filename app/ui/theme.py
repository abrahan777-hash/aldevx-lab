"""Sistema de diseño ultra premium y QSS para ALDEVX GAMEVERSE."""

from __future__ import annotations

THEMES: dict[str, dict[str, str]] = {
    "cian_neon": {
        "label": "Cian Eléctrico (Predeterminado)",
        "bg": "#05070d",
        "bg_alt": "#090d18",
        "sidebar": "#070b14",
        "surface": "#0d1424",
        "surface_elevated": "#111a2e",
        "surface_glass": "rgba(13, 20, 36, 0.76)",
        "surface_hover": "#152038",
        "border": "rgba(148, 163, 184, 0.14)",
        "border_strong": "rgba(148, 163, 184, 0.24)",
        "border_glow": "rgba(0, 212, 255, 0.55)",
        "accent": "#00d4ff",
        "accent_hover": "#47e3ff",
        "accent_secondary": "#2563eb",
        "accent_soft": "rgba(0, 212, 255, 0.12)",
        "accent_text": "#031018",
        "text": "#f1f5f9",
        "text_secondary": "#cbd5e1",
        "text_muted": "#7c8ea8",
        "danger": "#f43f5e",
        "danger_soft": "rgba(244, 63, 94, 0.12)",
        "success": "#10b981",
        "warning": "#f59e0b",
    },
    "azul_electrico": {
        "label": "Azul Intenso",
        "bg": "#04060c",
        "bg_alt": "#080d1a",
        "sidebar": "#060a14",
        "surface": "#0c1528",
        "surface_elevated": "#101c35",
        "surface_glass": "rgba(12, 21, 40, 0.76)",
        "surface_hover": "#152544",
        "border": "rgba(148, 163, 184, 0.14)",
        "border_strong": "rgba(148, 163, 184, 0.24)",
        "border_glow": "rgba(59, 130, 246, 0.60)",
        "accent": "#3b82f6",
        "accent_hover": "#60a5fa",
        "accent_secondary": "#06b6d4",
        "accent_soft": "rgba(59, 130, 246, 0.14)",
        "accent_text": "#ffffff",
        "text": "#f8fafc",
        "text_secondary": "#cbd5e1",
        "text_muted": "#8294b0",
        "danger": "#ef4444",
        "danger_soft": "rgba(239, 68, 68, 0.12)",
        "success": "#22c55e",
        "warning": "#eab308",
    },
    "obsidiana_violeta": {
        "label": "Obsidiana Cyber",
        "bg": "#06050c",
        "bg_alt": "#0b0917",
        "sidebar": "#090714",
        "surface": "#120f24",
        "surface_elevated": "#181430",
        "surface_glass": "rgba(18, 15, 36, 0.78)",
        "surface_hover": "#201a3d",
        "border": "rgba(196, 181, 253, 0.13)",
        "border_strong": "rgba(196, 181, 253, 0.24)",
        "border_glow": "rgba(139, 92, 246, 0.58)",
        "accent": "#8b5cf6",
        "accent_hover": "#a78bfa",
        "accent_secondary": "#06b6d4",
        "accent_soft": "rgba(139, 92, 246, 0.15)",
        "accent_text": "#ffffff",
        "text": "#f5f3ff",
        "text_secondary": "#ddd6fe",
        "text_muted": "#9086ad",
        "danger": "#f43f5e",
        "danger_soft": "rgba(244, 63, 94, 0.12)",
        "success": "#10b981",
        "warning": "#f59e0b",
    },
}


def get_theme(theme_id: str) -> dict[str, str]:
    return THEMES.get(theme_id, THEMES["cian_neon"])


def build_stylesheet(theme_id: str = "cian_neon") -> str:
    t = get_theme(theme_id)
    return f"""
QMainWindow, QWidget {{
    background-color: {t['bg']};
    color: {t['text']};
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}}

QDialog {{
    background-color: {t['bg_alt']};
    color: {t['text']};
}}

QFrame#sidebar {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t['sidebar']}, stop:1 {t['bg']});
    border-right: 1px solid {t['border']};
}}

QFrame#topbar {{
    background-color: {t['bg_alt']};
    border-bottom: 1px solid {t['border']};
}}

QFrame#glassPanel {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t['surface_elevated']}, stop:1 {t['surface']});
    border: 1px solid {t['border']};
    border-radius: 14px;
}}

QFrame#glassPanel:hover {{
    border: 1px solid {t['border_strong']};
}}

QFrame#card {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t['surface_elevated']}, stop:1 {t['surface']});
    border: 1px solid {t['border']};
    border-radius: 16px;
}}

QFrame#card:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t['surface_hover']}, stop:1 {t['surface']});
    border: 1px solid {t['border_glow']};
}}

QFrame#heroBanner {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 20px;
}}

QFrame#recentStrip {{
    background-color: {t['surface_glass']};
    border: 1px solid {t['border']};
    border-radius: 14px;
}}

QLabel#brandTitle {{
    font-size: 19px;
    font-weight: 800;
    letter-spacing: 2px;
    color: {t['text']};
    background: transparent;
}}

QLabel#brandSub {{
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2.6px;
    color: {t['accent']};
    background: transparent;
}}

QLabel#sectionTitle {{
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 0.2px;
    color: {t['text']};
    background: transparent;
}}

QLabel#muted {{
    color: {t['text_muted']};
    background: transparent;
}}

QLabel#pill {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 12px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
    color: {t['text_secondary']};
}}

QPushButton {{
    background-color: {t['surface_elevated']};
    border: 1px solid {t['border_strong']};
    border-radius: 12px;
    padding: 8px 15px;
    color: {t['text']};
    font-weight: 600;
    min-height: 20px;
}}

QPushButton:hover {{
    background-color: {t['surface_hover']};
    border-color: {t['border_glow']};
}}

QPushButton:pressed {{
    background-color: {t['surface']};
}}

QPushButton:disabled {{
    background-color: {t['surface']};
    border-color: {t['border']};
    color: {t['text_muted']};
}}

QPushButton#primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent']}, stop:1 {t['accent_secondary']});
    color: {t['accent_text']};
    border: none;
    border-radius: 12px;
    padding: 9px 19px;
    font-weight: 800;
    letter-spacing: 0.5px;
}}

QPushButton#primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent_hover']}, stop:1 {t['accent']});
}}

QPushButton#primary:pressed {{
    background-color: {t['accent_secondary']};
}}

QPushButton#danger {{
    background-color: {t['danger_soft']};
    border: 1px solid rgba(244, 63, 94, 0.45);
    border-radius: 12px;
    color: {t['danger']};
    font-weight: 700;
}}

QPushButton#danger:hover {{
    background-color: {t['danger']};
    border-color: {t['danger']};
    color: #ffffff;
}}

QPushButton#navBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-left: 3px solid transparent;
    border-radius: 11px;
    padding: 9px 13px;
    text-align: left;
    color: {t['text_muted']};
    font-weight: 600;
    font-size: 13px;
}}

QPushButton#navBtn:hover {{
    background-color: rgba(148, 163, 184, 0.08);
    color: {t['text']};
}}

QPushButton#navBtn[active="true"] {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent_soft']}, stop:1 transparent);
    color: {t['text']};
    border: 1px solid rgba(0, 212, 255, 0.16);
    border-left: 3px solid {t['accent']};
    font-weight: 700;
}}

QPushButton#iconBtn {{
    background-color: rgba(5, 7, 13, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 9px;
    padding: 4px;
    min-height: 0px;
}}

QPushButton#iconBtn:hover {{
    border-color: {t['accent']};
    background-color: rgba(13, 20, 36, 0.92);
}}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background-color: {t['surface']};
    border: 1px solid {t['border_strong']};
    border-radius: 12px;
    padding: 8px 13px;
    color: {t['text']};
    selection-background-color: {t['accent']};
    selection-color: {t['accent_text']};
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {t['accent']};
    background-color: {t['surface_elevated']};
}}

QComboBox::drop-down {{
    border: none;
    padding-right: 10px;
}}

QComboBox QAbstractItemView {{
    background-color: {t['surface_elevated']};
    border: 1px solid {t['border_strong']};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: {t['accent_soft']};
    selection-color: {t['text']};
    outline: none;
}}

QMenu {{
    background-color: {t['surface_elevated']};
    border: 1px solid {t['border_strong']};
    border-radius: 12px;
    padding: 6px;
    color: {t['text']};
}}

QMenu::item {{
    padding: 8px 16px;
    border-radius: 8px;
}}

QMenu::item:selected {{
    background-color: {t['accent_soft']};
    color: {t['accent']};
}}

QMenu::separator {{
    height: 1px;
    background: {t['border']};
    margin: 5px 8px;
}}

QCheckBox {{
    spacing: 8px;
    color: {t['text']};
    background: transparent;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 6px;
    border: 1px solid {t['border_strong']};
    background-color: {t['surface']};
}}

QCheckBox::indicator:checked {{
    background-color: {t['accent']};
    border-color: {t['accent']};
}}

QListWidget, QTableWidget {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 14px;
    padding: 6px;
    gridline-color: {t['border']};
}}

QHeaderView::section {{
    background-color: {t['bg_alt']};
    color: {t['text_muted']};
    border: none;
    border-bottom: 1px solid {t['border']};
    padding: 9px;
    font-weight: 700;
}}

QProgressBar {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    text-align: center;
    color: {t['text']};
    height: 14px;
    font-size: 11px;
    font-weight: 700;
}}

QProgressBar::chunk {{
    border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent']}, stop:1 {t['accent_secondary']});
}}

QScrollArea {{
    background: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 4px 2px;
}}

QScrollBar::handle:vertical {{
    background: rgba(148, 163, 184, 0.22);
    border-radius: 4px;
    min-height: 32px;
}}

QScrollBar::handle:vertical:hover {{
    background: {t['accent']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px 4px;
}}

QScrollBar::handle:horizontal {{
    background: rgba(148, 163, 184, 0.22);
    border-radius: 4px;
    min-width: 32px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {t['accent']};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

QStatusBar {{
    background-color: {t['bg_alt']};
    border-top: 1px solid {t['border']};
    color: {t['text_muted']};
    font-size: 11px;
    padding: 4px 16px;
}}

QTabWidget::pane {{
    border: 1px solid {t['border']};
    border-radius: 14px;
    background-color: {t['surface_glass']};
    padding: 10px;
}}

QTabBar::tab {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-bottom: none;
    border-top-left-radius: 11px;
    border-top-right-radius: 11px;
    padding: 9px 18px;
    color: {t['text_muted']};
    font-weight: 600;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    background-color: {t['surface_elevated']};
    color: {t['accent']};
    border-color: {t['border_glow']};
}}
"""
