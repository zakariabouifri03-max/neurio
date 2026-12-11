"""Network profiles (A slow Wi-Fi, B normal internet, C high-speed fiber) and connection steps.

The profile is re-evaluated while a download runs from three measurements: the throughput
of the last sampling window, the number of connection errors in the last minute, and the
time the server takes to answer a request. The profile only chooses limits; it never
changes the bytes that are downloaded.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from hyperdownload.config import BALANCED_CONNECTION_CAP, CONNECTION_LADDER, MIB


class NetworkProfile(str, Enum):
    SLOW_WIFI = "A"
    NORMAL = "B"
    FIBER = "C"


@dataclass(frozen=True)
class ProfileSpec:
    label: str
    max_connections: int      # AUTO ceiling in maximum performance mode
    retry_base_s: float       # first retry delay
    retry_max_s: float        # longest retry delay


PROFILE_SPECS: dict[NetworkProfile, ProfileSpec] = {
    NetworkProfile.SLOW_WIFI: ProfileSpec("Slow Wi-Fi", 4, 3.0, 60.0),
    NetworkProfile.NORMAL: ProfileSpec("Normal internet", 16, 1.0, 20.0),
    NetworkProfile.FIBER: ProfileSpec("High-speed fiber", 64, 0.5, 10.0),
}

SLOW_THROUGHPUT = 2.5 * MIB       # below this (bytes/s) the link counts as slow
FIBER_THROUGHPUT = 25 * MIB       # above this, with no errors, the link counts as fast
SLOW_LATENCY_S = 1.0
FIBER_LATENCY_S = 0.2
ERRORS_FOR_SLOW = 3


def classify(throughput: float, recent_errors: int, latency_s: Optional[float]) -> NetworkProfile:
    """Pick a profile from measured conditions. Unknown latency is treated as acceptable."""
    if recent_errors >= ERRORS_FOR_SLOW or (0 < throughput < SLOW_THROUGHPUT):
        return NetworkProfile.SLOW_WIFI
    if latency_s is not None and latency_s > SLOW_LATENCY_S:
        return NetworkProfile.SLOW_WIFI
    if (throughput >= FIBER_THROUGHPUT and recent_errors == 0
            and (latency_s is None or latency_s <= FIBER_LATENCY_S)):
        return NetworkProfile.FIBER
    return NetworkProfile.NORMAL


def auto_ceiling(profile: NetworkProfile, performance_mode: str) -> int:
    """Highest connection count AUTO may use for this profile and performance mode."""
    cap = PROFILE_SPECS[profile].max_connections
    if performance_mode == "balanced":
        cap = min(cap, BALANCED_CONNECTION_CAP)
    return cap


def step_connections(current: int, direction: int, ceiling: int) -> int:
    """Move one step along the connection ladder (1, 2, 4, ... 64), never above `ceiling`."""
    if direction > 0:
        higher = [c for c in CONNECTION_LADDER if current < c <= ceiling]
        return higher[0] if higher else current
    lower = [c for c in CONNECTION_LADDER if c < current]
    return lower[-1] if lower else current
