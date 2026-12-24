"""Hardware detection and hardware-aware model recommendations.

Never assumes GPU availability or large RAM. Recommendations are derived from
actual detected CPU/RAM/GPU resources so the platform stays responsive on
constrained machines.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Any

import psutil


@dataclass
class HardwareProfile:
    cpu_count: int
    cpu_name: str
    ram_total_gb: float
    ram_available_gb: float
    gpu_name: str | None
    gpu_vram_gb: float | None
    os_name: str
    tier: str  # "minimal" | "entry" | "balanced" | "high"
    recommended_models: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_gpu() -> tuple[str | None, float | None]:
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                text=True,
                timeout=3,
                stderr=subprocess.DEVNULL,
            ).strip().splitlines()[0]
            name, mem_mb = [p.strip() for p in out.split(",")]
            return name, round(float(mem_mb) / 1024, 1)
        except Exception:
            pass
    return None, None


def _cpu_name() -> str:
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "Unknown CPU"


def detect_hardware() -> HardwareProfile:
    vm = psutil.virtual_memory()
    ram_total = round(vm.total / (1024**3), 2)
    ram_avail = round(vm.available / (1024**3), 2)
    cpu_count = psutil.cpu_count(logical=True) or 1
    gpu_name, vram = detect_gpu()
    tier = "minimal"
    if ram_total >= 24 or (vram or 0) >= 12:
        tier = "high"
    elif ram_total >= 12 or (vram or 0) >= 6:
        tier = "balanced"
    elif ram_total >= 6:
        tier = "entry"

    recs = {
        "minimal": ["smollm2-135m-q4_1", "qwen2.5-0.5b-q4_k_m"],
        "entry": ["qwen2.5-0.5b-q4_k_m", "smollm2-135m-q4_1", "qwen2.5-1.5b-q4_k_m"],
        "balanced": ["qwen2.5-3b-q4_k_m", "qwen2.5-coder-1.5b-q4_k_m", "llama-3.2-3b-q4_k_m"],
        "high": ["qwen2.5-coder-7b-q4_k_m", "llama-3.1-8b-q4_k_m", "deepseek-coder-6.7b-q4_k_m"],
    }[tier]

    return HardwareProfile(
        cpu_count=cpu_count,
        cpu_name=_cpu_name(),
        ram_total_gb=ram_total,
        ram_available_gb=ram_avail,
        gpu_name=gpu_name,
        gpu_vram_gb=vram,
        os_name=platform.system(),
        tier=tier,
        recommended_models=recs,
    )
