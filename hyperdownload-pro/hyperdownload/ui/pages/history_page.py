"""Download history: every transfer ever started, with search, filters and bulk actions."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLineEdit,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QWidget)

from hyperdownload.models import Status
from hyperdownload.ui.icons import icon
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS, STATUS_COLORS
from hyperdownload.util import fmt_bytes, fmt_speed

_FILTERS = [
    ("All statuses", None),
    ("Completed", {Status.COMPLETED}),
    ("Failed", {Status.FAILED}),
    ("Cancelled", {Status.CANCELLED}),
    ("In progress", {Status.QUEUED, Status.PROBING, Status.DOWNLOADING, Status.WAITING,
                     Status.VERIFYING, Status.PAUSED}),
]


class HistoryPage(PageBase):
    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search file name or address…")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(260)
        self.search.textChanged.connect(self._rebuild)
        self.filter = QComboBox()
        for label, _ in _FILTERS:
            self.filter.addItem(label)
        self.filter.currentIndexChanged.connect(self._rebuild)

        retry = QPushButton("Retry selected")
        retry.setIcon(icon("retry", COLORS["text"], 16))
        retry.clicked.connect(self._retry_selected)
        remove = QPushButton("Remove selected")
        remove.setIcon(icon("trash", COLORS["text"], 16))
        remove.clicked.connect(self._remove_selected)
        clear = QPushButton("Clear finished")
        clear.setObjectName("danger")
        clear.setIcon(icon("clear", "#FCA5A5", 16))
        clear.clicked.connect(self._clear)
        self.add_header(make_header("Download history",
                                    "Every transfer, with its outcome. Clearing history never deletes files.",
                                    clear))

        bar = QHBoxLayout()
        bar.setSpacing(10)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.filter)
        bar.addWidget(retry)
        bar.addWidget(remove)
        self.body.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Added", "File", "Source", "Size", "Status", "Avg speed", "Finished"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setMinimumHeight(420)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        for col in (0, 2, 3, 4, 5, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.doubleClicked.connect(self._open_double_clicked)
        self.body.addWidget(self.table, 1)

        controller.changed.connect(self._rebuild)
        self._rebuild()

    def _matching(self):
        text = self.search.text().strip().lower()
        allowed = _FILTERS[self.filter.currentIndex()][1]
        for rec in self.controller.history():
            if allowed is not None and rec.status not in allowed:
                continue
            if text and text not in rec.filename.lower() and text not in rec.url.lower() \
                    and text not in rec.host.lower():
                continue
            yield rec

    def _rebuild(self) -> None:
        records = list(self._matching())
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(records))
        for row, rec in enumerate(records):
            added = datetime.fromtimestamp(rec.created_at).strftime("%d %b %Y %H:%M")
            finished = datetime.fromtimestamp(rec.completed_at).strftime("%d %b %Y %H:%M") if rec.completed_at else "—"
            size = fmt_bytes(rec.total_size or rec.downloaded) if (rec.total_size or rec.downloaded) else "—"
            speed = fmt_speed(rec.avg_speed) if rec.status == Status.COMPLETED else "—"
            cells = [added, rec.filename or rec.url, rec.host, size, rec.status.label, speed, finished]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, rec.id)
                if col == 4:
                    item.setForeground(QColor(STATUS_COLORS.get(rec.status.value, COLORS["muted"])))
                if col == 1 and rec.error:
                    item.setToolTip(rec.error)
                self.table.setItem(row, col, item)
        self.table.setSortingEnabled(False)

    def _selected_ids(self) -> list[int]:
        rows = {index.row() for index in self.table.selectionModel().selectedRows()}
        ids = []
        for row in sorted(rows):
            item = self.table.item(row, 0)
            if item is not None:
                ids.append(int(item.data(Qt.UserRole)))
        return ids

    def _retry_selected(self) -> None:
        for rid in self._selected_ids():
            self.controller.retry(rid)

    def _remove_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Remove from history")
        box.setText(f"Remove {len(ids)} item(s) from history? Files on disk are kept.")
        yes = box.addButton("Remove", QMessageBox.AcceptRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        for rid in ids:
            rec = self.controller.get(rid)
            if rec is None:
                continue
            if self.controller.engine.is_running(rid):
                self.controller.cancel(rid)
            else:
                self.controller.remove(rid, delete_file=False)

    def _clear(self) -> None:
        finished = sum(1 for d in self.controller.history() if d.status.is_final)
        if not finished:
            self.controller.message.emit("info", "There is no finished history to clear.")
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Clear history")
        box.setText(f"Clear {finished} finished item(s) from history? Downloaded files are kept on disk.")
        yes = box.addButton("Clear history", QMessageBox.DestructiveRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            removed = self.controller.clear_history()
            self.controller.message.emit("info", f"Cleared {removed} item(s) from history.")

    def _open_double_clicked(self, index) -> None:
        item = self.table.item(index.row(), 0)
        if item is not None:
            self.controller.open_location(int(item.data(Qt.UserRole)), select=True)
