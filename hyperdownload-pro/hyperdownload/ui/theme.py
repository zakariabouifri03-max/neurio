"""Dark theme: palette, colours and the application style sheet."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

# Palettes. `set_palette` swaps values in place before any widget is built.
PALETTES = {
    "navy": {
        "bg": "#0C0F16", "sidebar": "#10141E", "card": "#161B27", "card_hi": "#1D2331",
        "input": "#111521", "border": "#262D3E",
    },
    "black": {
        "bg": "#000000", "sidebar": "#070707", "card": "#101010", "card_hi": "#171717",
        "input": "#0A0A0A", "border": "#262626",
    },
}

COLORS = {
    "bg": "#0C0F16",
    "sidebar": "#10141E",
    "card": "#161B27",
    "card_hi": "#1D2331",
    "input": "#111521",
    "border": "#262D3E",
    "text": "#E8EBF3",
    "muted": "#8A93A8",
    "accent": "#5B8CFF",
    "accent_hi": "#7AA3FF",
    "accent2": "#8B5CF6",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "info": "#38BDF8",
}

def set_palette(name: str) -> None:
    COLORS.update(PALETTES.get(name, PALETTES["navy"]))


STATUS_COLORS = {
    "queued": "#8A93A8",
    "probing": "#38BDF8",
    "downloading": "#5B8CFF",
    "waiting": "#F59E0B",
    "verifying": "#A78BFA",
    "paused": "#F59E0B",
    "completed": "#22C55E",
    "failed": "#EF4444",
    "cancelled": "#8A93A8",
}


def _qss(c: dict[str, str]) -> str:
    return f"""
* {{ font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif; }}
QWidget {{ color: {c['text']}; font-size: 10pt; }}
QWidget#root, QWidget#pageHost {{ background: {c['bg']}; }}
QWidget#sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
QLabel#title {{ font-size: 20pt; font-weight: 600; }}
QLabel#subtitle, QLabel[muted="true"] {{ color: {c['muted']}; }}
QLabel#brand {{ font-size: 13pt; font-weight: 700; }}
QLabel#sectionTitle {{ font-size: 11pt; font-weight: 600; }}
QLabel#bigValue {{ font-size: 20pt; font-weight: 650; }}
QLabel#cardTitle {{ color: {c['muted']}; font-size: 9pt; font-weight: 600; }}
QLabel#warnText {{ color: {c['warning']}; }}
QLabel#errorText {{ color: {c['danger']}; }}
QLabel#okText {{ color: {c['success']}; }}
QLabel#fileName {{ font-size: 11pt; font-weight: 600; }}
QLabel#hint {{ color: {c['muted']}; font-size: 9pt; }}

QFrame[card="true"] {{
    background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px;
}}
QFrame[card="true"][hover="true"]:hover {{ border-color: {c['accent']}; background: {c['card_hi']}; }}
QFrame#infoBox {{ background: {c['input']}; border: 1px solid {c['border']}; border-radius: 10px; }}

QPushButton {{
    background: {c['card_hi']}; border: 1px solid {c['border']}; border-radius: 9px;
    padding: 8px 16px; font-weight: 500;
}}
QPushButton:hover {{ border-color: {c['accent']}; background: #242B3D; }}
QPushButton:pressed {{ background: #1A2030; }}
QPushButton:disabled {{ color: #5B6378; border-color: #1E2433; background: #131824; }}
QPushButton#primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c['accent']}, stop:1 {c['accent2']});
    border: none; color: white; font-weight: 650; padding: 9px 20px;
}}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c['accent_hi']}, stop:1 #9D74FF); }}
QPushButton#danger {{ color: #FCA5A5; border-color: #4A2328; background: #241A1F; }}
QPushButton#danger:hover {{ border-color: {c['danger']}; background: #33161C; }}
QPushButton#flat {{ background: transparent; border: none; padding: 6px 10px; color: {c['muted']}; }}
QPushButton#flat:hover {{ color: {c['text']}; background: {c['card_hi']}; }}
QToolButton#iconButton {{
    background: transparent; border: none; border-radius: 8px; padding: 6px;
}}
QToolButton#iconButton:hover {{ background: {c['card_hi']}; }}

QToolButton#nav {{
    background: transparent; border: none; border-radius: 10px; padding: 10px 14px;
    text-align: left; color: {c['muted']}; font-size: 10.5pt; font-weight: 500;
}}
QToolButton#nav:hover {{ background: {c['card']}; color: {c['text']}; }}
QToolButton#nav:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1B2340, stop:1 #1A1F33);
    color: {c['text']}; border-left: 3px solid {c['accent']};
}}

QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {c['input']}; border: 1px solid {c['border']}; border-radius: 9px;
    padding: 7px 10px; selection-background-color: {c['accent']};
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {c['card']}; border: 1px solid {c['border']}; selection-background-color: {c['card_hi']};
    outline: none; padding: 4px;
}}
QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; border: none; background: transparent; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 6px; border: 1px solid {c['border']}; background: {c['input']};
}}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2A3247; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3A4560; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar:horizontal {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

QTableWidget {{
    background: {c['card']}; border: 1px solid {c['border']}; border-radius: 12px;
    gridline-color: transparent; selection-background-color: #1F2A47; selection-color: {c['text']};
    alternate-background-color: #131824; outline: none;
}}
QTableWidget::item {{ padding: 6px 8px; border-bottom: 1px solid #1E2433; }}
QHeaderView::section {{
    background: {c['card']}; color: {c['muted']}; border: none; border-bottom: 1px solid {c['border']};
    padding: 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: {c['card']}; border: none; }}

QStatusBar {{ background: {c['sidebar']}; border-top: 1px solid {c['border']}; color: {c['muted']}; }}
QStatusBar QLabel {{ color: {c['muted']}; padding: 0 6px; }}
QMenu {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['card_hi']}; }}
QToolTip {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 6px; }}
QMessageBox {{ background: {c['card']}; }}
QMessageBox QLabel {{ color: {c['text']}; min-width: 380px; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 8px; }}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(COLORS["bg"]))
    palette.setColor(QPalette.WindowText, QColor(COLORS["text"]))
    palette.setColor(QPalette.Base, QColor(COLORS["input"]))
    palette.setColor(QPalette.AlternateBase, QColor(COLORS["card"]))
    palette.setColor(QPalette.Text, QColor(COLORS["text"]))
    palette.setColor(QPalette.Button, QColor(COLORS["card_hi"]))
    palette.setColor(QPalette.ButtonText, QColor(COLORS["text"]))
    palette.setColor(QPalette.Highlight, QColor(COLORS["accent"]))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ToolTipBase, QColor(COLORS["card"]))
    palette.setColor(QPalette.ToolTipText, QColor(COLORS["text"]))
    app.setPalette(palette)
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    app.setStyleSheet(_qss(COLORS))
