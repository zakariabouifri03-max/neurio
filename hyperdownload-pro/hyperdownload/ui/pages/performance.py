"""Performance monitor: system load, this app's footprint and per-download connection state."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hyperdownload.engine.profiles import PROFILE_SPECS, NetworkProfile
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import Card, StatCard
from hyperdownload.util import fmt_bytes, fmt_speed

_PROFILE_NAMES = {p.value: f"{p.value} · {PROFILE_SPECS[p].label}" for p in NetworkProfile}


class PerformancePage(PageBase):
    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self.add_header(make_header("Performance Monitor",
                                    "How much CPU, memory, disk and network the app uses, and how each "
                                    "download is connected. Figures update every second."))

        grid = QGridLayout()
        grid.setSpacing(16)
        self.cpu = StatCard("System CPU", "cpu", COLORS["warning"])
        self.app_cpu = StatCard("HyperDownload CPU", "cpu", COLORS["accent2"])
        self.ram = StatCard("System memory", "ram", COLORS["info"])
        self.app_ram = StatCard("HyperDownload memory", "ram", COLORS["accent2"])
        self.disk = StatCard("Download drive", "folder", COLORS["warning"])
        self.net = StatCard("Network rate", "network", COLORS["success"])
        for i, card in enumerate((self.cpu, self.app_cpu, self.ram, self.app_ram, self.disk, self.net)):
            grid.addWidget(card, i // 3, i % 3)
        self.body.addLayout(grid)

        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)
        title = QLabel("Downloads in progress")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        hint = QLabel("Connections in use, the limit the network profile allows, and the measured speed.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._rows = QVBoxLayout()
        self._rows.setSpacing(6)
        layout.addLayout(self._rows)
        self.body.addWidget(card)
        self.body.addStretch(1)

        controller.stats.connect(self._on_stats)

    def _on_stats(self, s: dict) -> None:
        self.cpu.set_value(f"{s['cpu']:.0f}%", "Whole computer")
        self.app_cpu.set_value(f"{s['app_cpu']:.1f}%", "This process")
        self.ram.set_value(f"{s['ram_percent']:.0f}%",
                           f"{fmt_bytes(s['ram_used'])} of {fmt_bytes(s['ram_total'])} in use")
        self.app_ram.set_value(fmt_bytes(s["app_ram"]), "Resident memory of this process")
        if s.get("disk_free") is not None:
            self.disk.set_value(fmt_bytes(s["disk_free"]), f"free of {fmt_bytes(s['disk_total'])}")
        else:
            self.disk.set_value("—", "Download folder not available")
        self.net.set_value(fmt_speed(s["net_rate"]), "All network interfaces")
        self._rebuild(s.get("details", []))

    def _rebuild(self, details: list[dict]) -> None:
        while self._rows.count():
            item = self._rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not details:
            empty = QLabel("No downloads are transferring right now.")
            empty.setObjectName("subtitle")
            self._rows.addWidget(empty)
            return
        for d in details:
            row = QHBoxLayout()
            name = QLabel(d["name"])
            name.setObjectName("fileName")
            name.setStyleSheet("font-size: 10pt;")
            name.setMinimumWidth(220)
            profile = _PROFILE_NAMES.get(d.get("profile") or "", "Measuring…")
            prof = QLabel(profile)
            prof.setObjectName("hint")
            ceiling = d.get("ceiling")
            conn = QLabel(f"{d['connections']} / {ceiling} connections" if ceiling else
                          f"{d['connections']} connections")
            conn.setObjectName("hint")
            speed = QLabel(fmt_speed(d["speed"]))
            speed.setStyleSheet(f"color: {COLORS['accent_hi']}; font-weight: 600;")
            speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(name, 3)
            row.addWidget(prof, 2)
            row.addWidget(conn, 2)
            row.addWidget(speed, 1)
            holder = QWidget()
            holder.setLayout(row)
            self._rows.addWidget(holder)
