"""Active and Completed download pages built from DownloadCard widgets."""
from __future__ import annotations

import os
import time
from datetime import datetime

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget

from hyperdownload.models import Priority, Status
from hyperdownload.ui.icons import icon
from hyperdownload.ui.pages.base import PageBase, empty_label, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import DownloadCard
from hyperdownload.util import fmt_bytes, fmt_eta, fmt_speed


def _confirm(parent: QWidget, title: str, text: str) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton("Yes", QMessageBox.AcceptRole)
    box.addButton("No", QMessageBox.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


class ActivePage(PageBase):
    """Queued, running, paused and failed downloads with per-item controls."""

    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self._cards: dict[int, DownloadCard] = {}
        self._pause_all = QPushButton("Pause all")
        self._pause_all.setIcon(icon("pause", COLORS["text"], 16))
        self._pause_all.clicked.connect(controller.pause_all)
        self._resume_all = QPushButton("Resume all")
        self._resume_all.setIcon(icon("play", COLORS["text"], 16))
        self._resume_all.clicked.connect(controller.resume_all)
        self.add_header(make_header(
            "Active downloads",
            "Running, queued, paused and failed transfers. Speed and ETA update live.",
            self._pause_all, self._resume_all))
        self._list = QVBoxLayout()
        self._list.setSpacing(12)
        self.body.addLayout(self._list)
        self._empty = empty_label("No active downloads.\nPaste a link on the Add Download page to get started.")
        self.body.addWidget(self._empty)
        self.body.addStretch(1)

        controller.changed.connect(self._rebuild)
        controller.stats.connect(lambda _s: self._update_cards())
        self._rebuild()

    # ---------------------------------------------------------------- list
    def _visible(self):
        return [d for d in self.controller.all() if d.status != Status.COMPLETED]

    def _rebuild(self) -> None:
        records = self._visible()
        wanted = [d.id for d in records]
        if wanted == list(self._cards):
            self._update_cards()
            return
        for card in self._cards.values():
            card.setParent(None)
            card.deleteLater()
        self._cards.clear()
        while self._list.count():
            self._list.takeAt(0)
        for rec in records:
            card = self._make_card(rec.id)
            self._cards[rec.id] = card
            self._list.addWidget(card)
        self._empty.setVisible(not records)
        self._update_cards()

    def _make_card(self, rid: int) -> DownloadCard:
        card = DownloadCard(rid)
        card.priority = QComboBox()
        for p in (Priority.HIGH, Priority.NORMAL, Priority.LOW):
            card.priority.addItem(f"Priority: {p.label}", int(p))
        card.priority.setToolTip("Queue priority")
        card.priority.currentIndexChanged.connect(
            lambda _i, c=card: self.controller.set_priority(c.rid, Priority(c.priority.currentData())))
        card.actions.addWidget(card.priority)
        card.btn_pause = card.add_action("Pause", "pause", lambda: self.controller.pause(rid))
        card.btn_resume = card.add_action("Resume", "play", lambda: self.controller.resume(rid), primary=True)
        card.btn_retry = card.add_action("Retry", "retry", lambda: self.controller.retry(rid), primary=True)
        card.btn_folder = card.add_action("Open folder", "folder", lambda: self.controller.open_location(rid, select=True))
        card.btn_cancel = card.add_action("Cancel", "cancel", lambda: self._cancel(rid), danger=True)
        card.btn_remove = card.add_action("Remove", "trash", lambda: self._remove(rid), danger=True)
        return card

    def _cancel(self, rid: int) -> None:
        rec = self.controller.get(rid)
        if rec and _confirm(self, "Cancel download",
                            f"Cancel \u201c{rec.filename or rec.url}\u201d? Its partial data will be deleted."):
            self.controller.cancel(rid)

    def _remove(self, rid: int) -> None:
        rec = self.controller.get(rid)
        if rec:
            self.controller.remove(rid, delete_file=False)

    def _update_cards(self) -> None:
        for rid, card in self._cards.items():
            rec = self.controller.get(rid)
            if rec is None:
                continue
            self._apply(card, rec)

    def _apply(self, card: DownloadCard, rec) -> None:
        status = rec.status
        card.name.setText(rec.filename or rec.url)
        mode = "parallel" if rec.supports_range else "single connection"
        card.host.setText(f"{rec.host}  ·  {mode}")
        card.badge.set_status(status)
        if rec.total_size:
            card.bar.set_value(rec.progress, animate=status == Status.DOWNLOADING)
        else:
            card.bar.set_indeterminate(status in (Status.DOWNLOADING, Status.PROBING))
            if status not in (Status.DOWNLOADING, Status.PROBING):
                card.bar.set_value(rec.progress, animate=False)

        if status == Status.DOWNLOADING:
            remaining = rec.remaining
            total = fmt_bytes(rec.total_size) if rec.total_size else "unknown size"
            meta = (f"{fmt_bytes(rec.downloaded)} of {total}  ·  {rec.progress * 100:.1f}%  ·  "
                    f"{fmt_speed(rec.speed)}  ·  ETA {fmt_eta(remaining, rec.speed)}  ·  "
                    f"{rec.connections} of {rec.max_connections} connections")
        elif status == Status.QUEUED:
            meta = f"Waiting in queue  ·  {rec.priority.label} priority  ·  {fmt_bytes(rec.downloaded)} received"
        elif status == Status.PAUSED:
            total = fmt_bytes(rec.total_size) if rec.total_size else "unknown size"
            meta = f"{fmt_bytes(rec.downloaded)} of {total}  ·  {rec.progress * 100:.1f}%  ·  saved, ready to resume"
        elif status == Status.PROBING:
            meta = "Connecting to the server and checking the file…"
        elif status == Status.WAITING:
            meta = "A file with this name already exists. Choose what to do in the prompt."
        elif status == Status.VERIFYING:
            meta = "Verifying the file size and checksum…"
        elif status == Status.FAILED:
            meta = f"Stopped after {fmt_bytes(rec.downloaded)} received. Retry resumes from the saved data."
        else:
            meta = "Cancelled."
        card.meta.setText(meta)

        if status == Status.FAILED:
            card.set_notice(rec.error, "error")
        elif status == Status.PAUSED and rec.error:
            card.set_notice(rec.error, "warn")
        elif rec.error and status in (Status.DOWNLOADING, Status.PROBING):
            card.set_notice(rec.error, "warn")
        else:
            card.set_notice("")

        active = status in (Status.QUEUED, Status.PROBING, Status.DOWNLOADING, Status.WAITING,
                            Status.VERIFYING)
        card.btn_pause.setVisible(active)
        card.btn_resume.setVisible(status == Status.PAUSED)
        card.btn_retry.setVisible(status in (Status.FAILED, Status.CANCELLED))
        card.btn_cancel.setVisible(status in (Status.QUEUED, Status.PAUSED, Status.PROBING,
                                              Status.DOWNLOADING, Status.WAITING))
        card.btn_remove.setVisible(status in (Status.FAILED, Status.CANCELLED))
        card.priority.setVisible(status in (Status.QUEUED, Status.PAUSED, Status.FAILED))
        if card.priority.isVisible() and card.priority.currentData() != int(rec.priority):
            card.priority.blockSignals(True)
            card.priority.setCurrentIndex(card.priority.findData(int(rec.priority)))
            card.priority.blockSignals(False)
        card.btn_folder.setVisible(bool(rec.dest_dir))


class CompletedPage(PageBase):
    """Finished downloads with quick actions to open, locate or delete them."""

    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by name or source…")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(self._rebuild)
        self.add_header(make_header("Completed downloads",
                                    "Files that were downloaded and verified successfully.",
                                    self.search))
        self._list = QVBoxLayout()
        self._list.setSpacing(12)
        self.body.addLayout(self._list)
        self._empty = empty_label("No completed downloads yet.")
        self.body.addWidget(self._empty)
        self.body.addStretch(1)
        controller.changed.connect(self._rebuild)
        self._rebuild()

    def _rebuild(self) -> None:
        while self._list.count():
            item = self._list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        query = self.search.text().strip().lower()
        records = [d for d in self.controller.completed()
                   if not query or query in d.filename.lower() or query in d.host.lower()]
        records.sort(key=lambda d: d.completed_at or 0, reverse=True)
        for rec in records:
            self._list.addWidget(self._make_card(rec))
        self._empty.setVisible(not records)
        if not records and self.controller.completed():
            self._empty.setText("No completed downloads match your filter.")
        else:
            self._empty.setText("No completed downloads yet.")

    def _make_card(self, rec) -> DownloadCard:
        card = DownloadCard(rec.id)
        card.name.setText(rec.filename)
        card.host.setText(rec.host)
        card.badge.set_status(Status.COMPLETED)
        card.bar.set_value(1.0, animate=False)
        when = datetime.fromtimestamp(rec.completed_at or time.time()).strftime("%d %b %Y, %H:%M")
        size = fmt_bytes(rec.total_size or rec.downloaded)
        verified = " · SHA-256 verified" if rec.sha256 else ""
        card.meta.setText(f"{size}  ·  average {fmt_speed(rec.avg_speed)}  ·  finished {when}{verified}\n"
                          f"{rec.final_path}")
        card.add_action("Open file", "open", lambda: self._open(rec.id), primary=True)
        card.add_action("Show in folder", "folder", lambda: self.controller.open_location(rec.id, select=True))
        card.add_action("Remove from list", "clear", lambda: self.controller.remove_completed(rec.id))
        card.add_action("Delete file", "trash", lambda: self._delete(rec.id), danger=True)
        return card

    def _open(self, rid: int) -> None:
        rec = self.controller.get(rid)
        if rec is None:
            return
        if not os.path.exists(rec.final_path):
            self.controller.message.emit("error", f"{rec.filename} is no longer at {rec.final_path}.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(rec.final_path))

    def _delete(self, rid: int) -> None:
        rec = self.controller.get(rid)
        if rec and _confirm(self, "Delete file",
                            f"Delete \u201c{rec.filename}\u201d from disk? This cannot be undone."):
            self.controller.remove(rid, delete_file=True)

