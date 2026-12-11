"""CPU, memory and network sampling for the dashboard (uses psutil, lightweight)."""
from __future__ import annotations

import os
import time

import psutil


class SystemStats:
    def __init__(self) -> None:
        self._proc = psutil.Process(os.getpid())
        self._cpus = psutil.cpu_count(logical=True) or 1
        psutil.cpu_percent(None)          # prime the counters: first call returns 0
        self._proc.cpu_percent(None)
        self._net_total = self._read_net()
        self._net_time = time.monotonic()

    @staticmethod
    def _read_net() -> int:
        try:
            counters = psutil.net_io_counters()
            return counters.bytes_recv + counters.bytes_sent
        except (OSError, RuntimeError):
            return 0

    def sample(self) -> dict:
        now = time.monotonic()
        total = self._read_net()
        elapsed = now - self._net_time
        net_rate = max(0.0, (total - self._net_total) / elapsed) if elapsed > 0 else 0.0
        self._net_total, self._net_time = total, now
        memory = psutil.virtual_memory()
        return {
            "cpu": psutil.cpu_percent(None),
            "ram_percent": memory.percent,
            "ram_used": memory.used,
            "ram_total": memory.total,
            "app_ram": self._proc.memory_info().rss,
            "app_cpu": self._proc.cpu_percent(None) / self._cpus,
            "net_rate": net_rate,
        }
