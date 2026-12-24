"""Real-time system resource monitor (psutil).

Reports CPU, RAM, and (where supported) per-process usage and model inference
status. Used by the execution observer / right panel. Never records the desktop
continuously - it only samples resource counters.
"""
from __future__ import annotations

import time
from typing import Dict, Any, Optional

try:
    import psutil
    _HAS_PSUTIL = True
except Exception:  # pragma: no cover
    _HAS_PSUTIL = False


class ResourceMonitor:
    def __init__(self, bus=None, interval: float = 1.0) -> None:
        self.bus = bus
        self.interval = interval
        self._last: Dict[str, Any] = {}
        self._running = False

    def sample(self) -> Dict[str, Any]:
        if not _HAS_PSUTIL:
            snap = {"available": False,
                    "cpu_percent": 0.0, "memory_percent": 0.0,
                    "memory_used_mb": 0, "memory_total_mb": 0,
                    "process_count": 0}
            self._last = snap
            return snap
        vm = psutil.virtual_memory()
        snap = {
            "available": True,
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": vm.percent,
            "memory_used_mb": int(vm.used / (1024 * 1024)),
            "memory_total_mb": int(vm.total / (1024 * 1024)),
            "process_count": len(psutil.pids()),
            "ts": time.time(),
        }
        self._last = snap
        if self.bus is not None:
            from ..core.events import EventType
            self.bus.emit_simple(EventType.RESOURCE, "monitor", **snap)
        return snap

    def latest(self) -> Dict[str, Any]:
        return self._last or self.sample()

    def model_status(self, model_manager) -> Dict[str, Any]:
        if model_manager is None:
            return {"loaded": [], "available_count": 0}
        return {
            "loaded": list(getattr(model_manager, "_backends", {}).keys()),
            "available_count": len(model_manager.capabilities),
            "offline_fallback": True,
        }
