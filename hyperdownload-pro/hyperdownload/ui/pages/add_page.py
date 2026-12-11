"""Add Download: paste links, check them against the server, then queue them."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox,
                               QVBoxLayout, QCheckBox, QWidget)

from hyperdownload.config import MAX_CONNECTIONS_LIMIT, SPLIT_CHOICES
from hyperdownload.models import Priority
from hyperdownload.ui.icons import icon
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import Card
from hyperdownload.util import fmt_bytes, sanitize_filename


class _Relay(QObject):
    """Carries engine-thread results back to the GUI thread (Qt queues the call)."""
    done = Signal(object)


class AddPage(PageBase):
    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self._relay = _Relay(self)
        self._relay.done.connect(self._on_probe_done)
        self._last_probe = None

        self.add_header(make_header(
            "Add download",
            "Paste one link per line. Files are split across parallel connections when the server supports byte ranges."))

        # ---------------- links
        links = Card()
        lv = QVBoxLayout(links)
        lv.setContentsMargins(22, 20, 22, 20)
        lv.setSpacing(10)
        label = QLabel("Download links")
        label.setObjectName("sectionTitle")
        lv.addWidget(label)
        self.urls = QPlainTextEdit()
        self.urls.setPlaceholderText("https://example.com/files/setup.exe\nhttps://example.com/videos/clip.mp4")
        self.urls.setMinimumHeight(110)
        self.urls.textChanged.connect(self._on_text_changed)
        lv.addWidget(self.urls)
        row = QHBoxLayout()
        paste = QPushButton("Paste from clipboard")
        paste.setIcon(icon("clipboard", COLORS["text"], 16))
        paste.clicked.connect(self._paste)
        self.check_btn = QPushButton("Check link")
        self.check_btn.setIcon(icon("search", COLORS["text"], 16))
        self.check_btn.clicked.connect(self._check)
        row.addWidget(paste)
        row.addWidget(self.check_btn)
        row.addStretch(1)
        lv.addLayout(row)

        self.info = QFrame()
        self.info.setObjectName("infoBox")
        grid = QGridLayout(self.info)
        grid.setContentsMargins(16, 14, 16, 14)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        self._info_labels: dict[str, QLabel] = {}
        for i, key in enumerate(("File name", "File size", "Parallel download", "Server address")):
            k = QLabel(key)
            k.setObjectName("hint")
            v = QLabel("—")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(k, i, 0, Qt.AlignTop)
            grid.addWidget(v, i, 1)
            self._info_labels[key] = v
        grid.setColumnStretch(1, 1)
        self.info.hide()
        lv.addWidget(self.info)
        self.body.addWidget(links)

        # ---------------- options
        options = Card()
        ov = QVBoxLayout(options)
        ov.setContentsMargins(22, 20, 22, 20)
        ov.setSpacing(12)
        opt_title = QLabel("Options")
        opt_title.setObjectName("sectionTitle")
        ov.addWidget(opt_title)
        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(12)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        folder_row = QHBoxLayout()
        self.folder = QLineEdit(controller.settings.download_dir)
        browse = QPushButton("Browse…")
        browse.setIcon(icon("folder", COLORS["text"], 16))
        browse.clicked.connect(self._browse)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(browse)
        form.addRow("Save to", folder_row)

        self.filename = QLineEdit()
        self.filename.setPlaceholderText("Detected automatically from the server")
        form.addRow("File name", self.filename)

        self.segments = QComboBox()
        descriptions = {8: "8 segments · light", 16: "16 segments · balanced", 32: "32 segments · maximum"}
        for count in SPLIT_CHOICES:
            self.segments.addItem(descriptions[count], count)
        self.segments.setCurrentIndex(max(0, SPLIT_CHOICES.index(controller.settings.default_segments)))
        form.addRow("Split into", self.segments)

        self.connections = QSpinBox()
        self.connections.setRange(1, MAX_CONNECTIONS_LIMIT)
        self.connections.setValue(controller.settings.max_connections)
        self.connections.setSuffix(" connections")
        form.addRow("Connections", self.connections)

        self.priority = QComboBox()
        for p in (Priority.HIGH, Priority.NORMAL, Priority.LOW):
            self.priority.addItem(p.label, int(p))
        self.priority.setCurrentIndex(1)
        form.addRow("Queue priority", self.priority)

        self.sha = QLineEdit()
        self.sha.setPlaceholderText("Optional: expected SHA-256 checksum (64 hex characters)")
        form.addRow("Checksum", self.sha)

        self.start_now = QCheckBox("Start immediately when a slot is free")
        self.start_now.setChecked(True)
        form.addRow("", self.start_now)
        ov.addLayout(form)
        self.body.addWidget(options)

        # ---------------- actions
        foot = QHBoxLayout()
        self.message = QLabel("")
        self.message.setWordWrap(True)
        foot.addWidget(self.message, 1)
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear)
        add = QPushButton("Add to downloads")
        add.setObjectName("primary")
        add.setIcon(icon("download", "#FFFFFF", 16))
        add.clicked.connect(self._add)
        foot.addWidget(clear)
        foot.addWidget(add)
        self.body.addLayout(foot)
        self.body.addStretch(1)

    # ------------------------------------------------------------ helpers
    def _set_message(self, text: str, kind: str = "info") -> None:
        colors = {"info": COLORS["muted"], "success": COLORS["success"],
                  "error": COLORS["danger"], "warn": COLORS["warning"]}
        self.message.setStyleSheet(f"color: {colors.get(kind, COLORS['muted'])};")
        self.message.setText(text)

    def _lines(self) -> list[str]:
        return [line.strip() for line in self.urls.toPlainText().splitlines() if line.strip()]

    def set_url(self, url: str) -> None:
        self.urls.setPlainText(url)
        self.urls.moveCursor(self.urls.textCursor().End)

    def _on_text_changed(self) -> None:
        if self._last_probe is not None:
            self.info.hide()
            self._last_probe = None

    def _paste(self) -> None:
        text = QApplication.clipboard().text().strip()
        if not text:
            self._set_message("The clipboard does not contain text.", "warn")
            return
        self.urls.setPlainText("\n".join(line.strip() for line in text.splitlines() if line.strip()))

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose download folder", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def _clear(self) -> None:
        self.urls.clear()
        self.filename.clear()
        self.sha.clear()
        self.info.hide()
        self._set_message("")

    # --------------------------------------------------------------- probe
    def _check(self) -> None:
        from hyperdownload.util import validate_url
        lines = self._lines()
        if not lines:
            self._set_message("Paste a link first.", "warn")
            return
        try:
            url = validate_url(lines[0])
        except ValueError as exc:
            self._set_message(str(exc), "error")
            return
        self.check_btn.setEnabled(False)
        self._set_message("Checking the server…", "info")
        future = self.controller.engine.probe(url)
        future.add_done_callback(lambda f: self._relay.done.emit(f))

    def _on_probe_done(self, future) -> None:
        self.check_btn.setEnabled(True)
        if future.cancelled():
            self._set_message("The check was cancelled.", "warn")
            return
        error = future.exception()
        if error is not None:
            self._set_message(f"Could not reach the link: {error or type(error).__name__}", "error")
            self.info.hide()
            return
        res = future.result()
        self._last_probe = res
        self._info_labels["File name"].setText(sanitize_filename(res.filename) if res.filename else "Not provided by the server")
        size = fmt_bytes(res.total_size) if res.total_size is not None else "Not reported by the server"
        self._info_labels["File size"].setText(size)
        if res.supports_range and res.total_size:
            self._info_labels["Parallel download"].setText(
                "Yes · the server accepts byte ranges, so the file can be split safely.")
        else:
            self._info_labels["Parallel download"].setText(
                "No · the server does not support byte ranges, so one connection is used.")
        from urllib.parse import urlsplit
        host = urlsplit(res.final_url).hostname or ""
        self._info_labels["Server address"].setText(host)
        self.info.show()
        self._set_message("Link is reachable.", "success")
        if not self.filename.text() and res.filename:
            self.filename.setPlaceholderText(f"Server name: {sanitize_filename(res.filename)}")

    # ----------------------------------------------------------------- add
    def _add(self) -> None:
        lines = self._lines()
        if not lines:
            self._set_message("Paste at least one link.", "warn")
            return
        filename = self.filename.text().strip() if len(lines) == 1 else ""
        queued, errors = 0, []
        for line in lines:
            try:
                self.controller.add(
                    url=line,
                    dest_dir=self.folder.text(),
                    filename=filename,
                    segments=int(self.segments.currentData()),
                    connections=int(self.connections.value()),
                    priority=Priority(int(self.priority.currentData())),
                    sha256=self.sha.text() if len(lines) == 1 else "",
                    start=self.start_now.isChecked(),
                )
                queued += 1
            except ValueError as exc:
                errors.append(f"{line[:60]}: {exc}")
            except OSError as exc:
                errors.append(f"Could not use the folder: {exc}")
        if queued:
            self.urls.clear()
            self.filename.clear()
            self.sha.clear()
            self.info.hide()
        if errors and queued:
            self._set_message(f"Added {queued}. Skipped {len(errors)}: " + " · ".join(errors), "warn")
        elif errors:
            self._set_message(" · ".join(errors), "error")
        else:
            verb = "Added" if self.start_now.isChecked() else "Queued (paused)"
            self._set_message(f"{verb} {queued} download{'s' if queued != 1 else ''}. "
                              "Track progress in Active Downloads.", "success")
