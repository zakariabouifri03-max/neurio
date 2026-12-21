"""Dark charcoal + purple theme stylesheet."""
from __future__ import annotations

QSS = """
* { font-family: "Segoe UI", "Inter", system-ui, sans-serif; color: #EDEDF2; }
QMainWindow, QWidget#root { background: #101014; }
QWidget#sidebar { background: #17171E; border-right: 1px solid #26262F; }
QWidget#rightpanel { background: #17171E; border-left: 1px solid #26262F; }
QWidget#bottombar { background: #17171E; border-top: 1px solid #26262F; }
QLabel#logo { font-size: 20px; font-weight: 700; color: #FFFFFF; }
QLabel#subtitle { color: #9B8EC4; font-size: 11px; }
QPushButton#navbtn {
    text-align: left; padding: 9px 12px; border: none; border-radius: 8px;
    background: transparent; color: #C9C9D4; font-size: 13px;
}
QPushButton#navbtn:hover { background: #23232E; }
QPushButton#navbtn[active="true"] { background: #3B2A63; color: #FFFFFF; }
QPushButton#navbtn:disabled { color: #55555F; }
QPushButton {
    background: #26262F; border: 1px solid #34343F; border-radius: 8px;
    padding: 7px 14px; font-size: 13px;
}
QPushButton:hover { background: #30303C; }
QPushButton#primary { background: #7C3AED; border-color: #7C3AED; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #8B5CF6; }
QPushButton#danger { background: #3A1D24; border-color: #7F1D2D; color: #FDA4AF; }
QPushButton#danger:hover { background: #4A2430; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #1C1C24; border: 1px solid #34343F; border-radius: 8px;
    padding: 7px 10px; font-size: 13px; selection-background-color: #7C3AED;
}
QComboBox::drop-down { border: none; }
QListWidget, QTreeWidget, QTableWidget {
    background: #141419; border: 1px solid #26262F; border-radius: 10px;
    outline: none;
}
QListWidget::item, QTreeWidget::item { padding: 6px 8px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #3B2A63; }
QHeaderView::section { background: #1C1C24; color: #C9C9D4; border: none; padding: 6px; }
QProgressBar { background: #23232E; border: 1px solid #34343F; border-radius: 6px; height: 12px; text-align: center; font-size: 10px; }
QProgressBar::chunk { background: #7C3AED; border-radius: 5px; }
QLabel#h1 { font-size: 17px; font-weight: 700; }
QLabel#muted { color: #8E8E9C; font-size: 12px; }
QLabel#pill { background: #26262F; border-radius: 10px; padding: 3px 10px; font-size: 11px; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #34343F; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #26262F; color: #EDEDF2; border: 1px solid #7C3AED; padding: 5px; }
"""
