"""Dashboard: live speed, totals, system load and the real-time speed graph."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from hyperdownload.config import MIB
from hyperdownload.models import Status
from hyperdownload.ui.icons import icon
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import Card, SpeedGraph, StatCard
from hyperdownload.util import fmt_bytes, fmt_speed, fmt_duration


class DashboardPage(PageBase):
    navigate = Signal(str)

    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        new_btn = QPushButton("New download")
        new_btn.setObjectName("primary")
        new_btn.setIcon(icon("add", "#FFFFFF", 16))
        new_btn.clicked.connect(lambda: self.navigate.emit("add"))
        self.add_header(make_header("Dashboard",
                                    "Live overview of your transfers, system load and bandwidth.",
                                    new_btn))

        row1 = QGridLayout()
        row1.setSpacing(16)
        self.speed_card = StatCard("Current speed", "speed", COLORS["accent"])
        self.avg_card = StatCard("Average speed", "stack", COLORS["accent2"])
        self.total_card = StatCard("Total downloaded", "total", COLORS["success"])
        self.active_card = StatCard("Active downloads", "active", COLORS["info"])
        for col, card in enumerate((self.speed_card, self.avg_card, self.total_card, self.active_card)):
            row1.addWidget(card, 0, col)
        self.body.addLayout(row1)

        row2 = QGridLayout()
        row2.setSpacing(16)
        self.cpu_card = StatCard("CPU usage", "cpu", COLORS["warning"])
        self.ram_card = StatCard("RAM usage", "ram", COLORS["info"])
        self.net_card = StatCard("Network usage", "network", COLORS["success"])
        for col, card in enumerate((self.cpu_card, self.ram_card, self.net_card)):
            row2.addWidget(card, 0, col)
        self.body.addLayout(row2)

        row3 = QGridLayout()
        row3.setSpacing(16)
        self.eta_card = StatCard("Remaining time", "history", COLORS["accent_hi"])
        self.peak_card = StatCard("Peak speed", "speed", COLORS["accent"])
        self.disk_card = StatCard("Disk free", "folder", COLORS["warning"])
        self.conn_card = StatCard("Connections per file", "priority", COLORS["accent2"])
        for col, card in enumerate((self.eta_card, self.peak_card, self.disk_card, self.conn_card)):
            row3.addWidget(card, 0, col)
        self.body.addLayout(row3)

        graph_card = Card()
        graph_layout = QVBoxLayout(graph_card)
        graph_layout.setContentsMargins(20, 16, 20, 16)
        head = QHBoxLayout()
        title = QLabel("Real-time download speed")
        title.setObjectName("sectionTitle")
        self.graph_note = QLabel("Last two minutes")
        self.graph_note.setObjectName("hint")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.graph_note)
        graph_layout.addLayout(head)
        self.graph = SpeedGraph()
        graph_layout.addWidget(self.graph)
        self.body.addWidget(graph_card)

        recent = Card()
        recent_layout = QVBoxLayout(recent)
        recent_layout.setContentsMargins(20, 16, 20, 16)
        recent_title = QLabel("Recently completed")
        recent_title.setObjectName("sectionTitle")
        recent_layout.addWidget(recent_title)
        self._recent_box = QVBoxLayout()
        self._recent_box.setSpacing(6)
        recent_layout.addLayout(self._recent_box)
        self.body.addWidget(recent)
        self.body.addStretch(1)

        controller.stats.connect(self._on_stats)
        controller.changed.connect(self._refresh_recent)
        self._refresh_recent()

    def _on_stats(self, s: dict) -> None:
        self.speed_card.set_value(fmt_speed(s["speed"]), "Downloading now")
        self.avg_card.set_value(fmt_speed(s["average"]), "Over active transfer time")
        self.total_card.set_value(fmt_bytes(s["lifetime"]), f"{s['completed']} files completed")
        self.active_card.set_value(str(s["active"]), f"{s['queued']} waiting in queue")
        self.cpu_card.set_value(f"{s['cpu']:.0f}%", f"This app: {s['app_cpu']:.1f}%")
        self.ram_card.set_value(f"{s['ram_percent']:.0f}%",
                                f"{fmt_bytes(s['ram_used'])} of {fmt_bytes(s['ram_total'])} · app {fmt_bytes(s['app_ram'])}")
        self.net_card.set_value(fmt_speed(s["net_rate"]), "All network interfaces")
        self.graph.push(s["speed"] / MIB)
        peak = max(s["history"]) if s["history"] else 0.0
        self.peak_card.set_value(fmt_speed(peak), "Highest in the last two minutes")
        eta = s.get("eta")
        self.eta_card.set_value(fmt_duration(eta) if eta is not None else "—",
                                f"{fmt_bytes(s.get('remaining') or 0)} left in active files")
        if s.get("disk_free") is not None:
            self.disk_card.set_value(fmt_bytes(s["disk_free"]),
                                     f"of {fmt_bytes(s['disk_total'])} on the download drive")
        else:
            self.disk_card.set_value("—", "Download folder not available")
        details = s.get("details", [])
        if details:
            self.conn_card.set_value(", ".join(str(d["connections"]) for d in details),
                                     f"{len(details)} downloading now")
        else:
            self.conn_card.set_value("—", "No downloads running")
        self.graph_note.setText(f"Peak {peak / MIB:.2f} MB/s · now {s['speed'] / MIB:.2f} MB/s")

    def _refresh_recent(self) -> None:
        while self._recent_box.count():
            item = self._recent_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        recent = [d for d in self.controller.history() if d.status == Status.COMPLETED][:5]
        if not recent:
            empty = QLabel("Nothing finished yet. Completed files will appear here.")
            empty.setObjectName("subtitle")
            self._recent_box.addWidget(empty)
            return
        for rec in recent:
            line = QHBoxLayout()
            name = QLabel(rec.filename)
            name.setObjectName("fileName")
            name.setStyleSheet("font-size: 10pt;")
            size = QLabel(f"{fmt_bytes(rec.total_size or rec.downloaded)} · {fmt_speed(rec.avg_speed)} avg")
            size.setObjectName("hint")
            size.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            line.addWidget(name, 1)
            line.addWidget(size)
            holder = QWidget()
            holder.setLayout(line)
            self._recent_box.addWidget(holder)
