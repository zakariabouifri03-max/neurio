"""Unit tests: network profiles, connection ladder, AUTO handling and new settings."""
import pytest

from hyperdownload.config import (AUTO, CONNECTION_LADDER, MIB, PERFORMANCE_MODES, Settings,
                                  _ladder_or_auto)
from hyperdownload.engine.profiles import NetworkProfile, auto_ceiling, classify, step_connections


def test_ladder_matches_requested_connection_counts():
    assert CONNECTION_LADDER == (1, 2, 4, 8, 16, 32, 64)


@pytest.mark.parametrize("value, expected", [
    (0, AUTO), (-3, AUTO), (None, AUTO), ("x", AUTO),
    (1, 1), (3, 2), (5, 4), (9, 8), (64, 64), (500, 64),
])
def test_connection_values_snap_to_ladder(value, expected):
    assert _ladder_or_auto(value) == expected


def test_classify_slow_wifi():
    assert classify(0.8 * MIB, 0, 0.1) == NetworkProfile.SLOW_WIFI
    assert classify(10 * MIB, 3, 0.1) == NetworkProfile.SLOW_WIFI   # repeated errors
    assert classify(10 * MIB, 0, 2.5) == NetworkProfile.SLOW_WIFI   # very slow answers


def test_classify_normal_and_fiber():
    assert classify(8 * MIB, 0, 0.1) == NetworkProfile.NORMAL
    assert classify(60 * MIB, 0, 0.05) == NetworkProfile.FIBER
    assert classify(60 * MIB, 1, 0.05) == NetworkProfile.NORMAL     # a fast link with an error is not fiber
    assert classify(0.0, 0, None) == NetworkProfile.NORMAL          # nothing measured yet


def test_auto_ceiling_per_profile_and_mode():
    assert auto_ceiling(NetworkProfile.SLOW_WIFI, "maximum") == 4
    assert auto_ceiling(NetworkProfile.NORMAL, "maximum") == 16
    assert auto_ceiling(NetworkProfile.FIBER, "maximum") == 64
    assert auto_ceiling(NetworkProfile.FIBER, "balanced") == 8


def test_step_connections_walks_the_ladder_within_ceiling():
    assert step_connections(4, +1, 64) == 8
    assert step_connections(64, +1, 64) == 64
    assert step_connections(8, +1, 4) == 8         # never above the ceiling
    assert step_connections(8, -1, 64) == 4
    assert step_connections(1, -1, 64) == 1


def test_settings_defaults_match_the_specification():
    s = Settings().normalized()
    assert s.max_connections == AUTO and s.default_segments == AUTO
    assert s.max_simultaneous == 3
    assert s.performance_mode == "maximum"
    assert s.speed_limit_kbps == 0
    assert s.auto_optimize is True and s.auto_resume is True
    assert s.theme == "navy" and s.notifications is True


def test_settings_reject_unknown_choices():
    s = Settings.from_dict({"performance_mode": "turbo", "theme": "neon", "default_segments": "nope"})
    assert s.performance_mode == "maximum" and s.theme == "navy" and s.default_segments == AUTO
    assert "balanced" in PERFORMANCE_MODES


def test_startup_is_a_no_op_off_windows():
    import sys
    from hyperdownload import startup
    if sys.platform == "win32":
        pytest.skip("Windows registry behaviour is covered on Windows only")
    assert startup.supported() is False
    assert startup.is_enabled() is False
    assert startup.set_enabled(True) is False
