"""Unit tests for pure helpers, segment planning, persistence and rate limiting."""
import asyncio
import time

import pytest

from hyperdownload.config import MIB, Settings
from hyperdownload.db import Store
from hyperdownload.engine.limiter import RateLimiter
from hyperdownload.engine.segments import plan_segments
from hyperdownload.models import Download, Priority, Status
from hyperdownload.util import (fmt_bytes, fmt_duration, fmt_speed, filename_from_content_disposition,
                                filename_from_url, sanitize_filename, unique_path, validate_url)


@pytest.mark.parametrize("url", ["https://example.com/a.zip", "http://10.0.0.1:8080/x?y=1"])
def test_valid_urls(url):
    assert validate_url("  " + url + "  ") == url


@pytest.mark.parametrize("url,message", [
    ("", "Please enter"),
    ("ftp://example.com/a.zip", "Only http"),
    ("example.com/a.zip", "Only http"),
    ("https://", "no host"),
    ("https://exa mple.com/a", "must not contain spaces"),
    ("https://example.com:99999/a", "invalid port"),
    ("https://example.com/" + "a" * 5000, "too long"),
])
def test_invalid_urls(url, message):
    with pytest.raises(ValueError, match=message):
        validate_url(url)


def test_filename_parsing():
    assert filename_from_content_disposition('attachment; filename="a b.zip"') == "a b.zip"
    assert filename_from_content_disposition("attachment; filename*=UTF-8''Quarterly%20Report.pdf") \
        == "Quarterly Report.pdf"
    assert filename_from_content_disposition("inline; filename=plain.txt") == "plain.txt"
    assert filename_from_content_disposition("") == ""
    assert filename_from_url("https://h.example/files/My%20File.iso?x=1") == "My File.iso"


@pytest.mark.parametrize("raw,expected", [
    ("../../evil.exe", "evil.exe"),
    ("C:\\Windows\\x.dll", "x.dll"),
    ("bad<name>:|?.txt", "bad_name____.txt"),
    ("CON.txt", "_CON.txt"),
    ("trailing dots...", "trailing dots"),
    ("", "download.bin"),
])
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_sanitize_long_name_keeps_extension():
    name = sanitize_filename("x" * 400 + ".zip")
    assert len(name) <= 200 and name.endswith(".zip")


def test_unique_path(tmp_path):
    base = tmp_path / "f.txt"
    assert unique_path(base) == str(base)
    base.write_text("x")
    assert unique_path(base).endswith("f (2).txt")
    (tmp_path / "f (2).txt").write_text("y")
    assert unique_path(base).endswith("f (3).txt")


def test_formatting():
    assert fmt_bytes(None) == "Unknown size"
    assert fmt_bytes(512) == "512 B"
    assert fmt_bytes(1536) == "1.50 KB"
    assert fmt_bytes(5 * MIB) == "5.00 MB"
    assert fmt_speed(2 * MIB) == "2.00 MB/s"
    assert fmt_duration(65) == "1m 05s"
    assert fmt_duration(3725) == "1h 02m 05s"
    assert fmt_duration(None) == "--:--"


@pytest.mark.parametrize("total,count", [(10 * MIB, 8), (10 * MIB, 16), (10 * MIB, 32),
                                         (100 * MIB + 7, 32), (3 * MIB, 16)])
def test_plan_segments_cover_file_exactly(total, count):
    segs = plan_segments(total, count)
    assert segs[0].start == 0 and segs[-1].end == total - 1
    for a, b in zip(segs, segs[1:]):
        assert b.start == a.end + 1
    assert sum(s.length for s in segs) == total
    assert len(segs) <= count


def test_plan_segments_respects_minimum_size_and_small_files():
    assert len(plan_segments(1 * MIB + 1, 32)) == 4          # 1 MiB / 256 KiB per segment
    assert len(plan_segments(MIB // 2, 32)) == 1             # below the split threshold
    assert plan_segments(None, 8)[0].end is None             # unknown size
    assert plan_segments(0, 8)[0].complete                   # empty file


def test_store_roundtrip(tmp_path):
    store = Store(tmp_path / "s.db")
    rec = Download(url="https://x.test/a.bin", dest_dir=str(tmp_path), filename="a.bin",
                   total_size=123, priority=Priority.HIGH, status=Status.PAUSED)
    rid = store.insert(rec)
    rec.downloaded = 42
    rec.status = Status.DOWNLOADING
    store.update(rec)
    got = store.get(rid)
    assert got.downloaded == 42 and got.status == Status.DOWNLOADING
    assert got.priority == Priority.HIGH and got.total_size == 123
    store.save_segments(rid, [(0, 0, 9, 5), (1, 10, None, 0)])
    assert store.load_segments(rid) == [(0, 0, 9, 5), (1, 10, None, 0)]
    store.kv_set("settings", {"a": 1})
    assert store.kv_get("settings") == {"a": 1}
    assert store.kv_get("missing", 7) == 7
    store.delete(rid)
    assert store.get(rid) is None and store.load_segments(rid) == []
    store.close()


def test_settings_normalisation():
    s = Settings.from_dict({"default_segments": 5, "max_connections": 999, "max_simultaneous": 0,
                            "conflict_policy": "nonsense", "unknown": 1})
    # invalid counts snap to the connection ladder (rounding down); AUTO stays AUTO
    assert s.default_segments == 4 and s.max_connections == 64 and s.max_simultaneous == 1
    assert s.conflict_policy == "ask"


def test_rate_limiter_enforces_rate():
    async def scenario():
        limiter = RateLimiter(200 * 1024)  # 200 KiB/s
        start = time.monotonic()
        for _ in range(4):
            await limiter.acquire(100 * 1024)
        return time.monotonic() - start

    elapsed = asyncio.run(scenario())
    assert 1.4 <= elapsed <= 2.5  # 400 KiB at 200 KiB/s is about 2 s (first slot is free)
