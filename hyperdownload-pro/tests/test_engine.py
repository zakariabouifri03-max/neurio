"""End-to-end tests of the download engine against the local HTTP test server."""
import hashlib
import os
import time

import pytest

from hyperdownload.config import MIB
from hyperdownload.engine.probe import probe
from hyperdownload.engine.job import DownloadJob
from hyperdownload.models import Status
from testserver import payload

SIZE = 6 * MIB + 123_457  # not a multiple of anything convenient


def digest(size: int) -> str:
    return hashlib.sha256(payload(size)).hexdigest()


def read(path) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def wait_status(env, rec, status, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if env.store.get(rec.id).status == status:
            return
        time.sleep(0.05)
    raise AssertionError(f"never reached {status}, last={env.store.get(rec.id).status}")


def part_files(folder):
    return [f for f in os.listdir(folder) if f.endswith(".hdpart")]


def test_probe_detects_range_support_and_size(server, env):
    import asyncio
    import aiohttp
    from hyperdownload.engine.service import make_ssl_context

    async def scenario(path):
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            return await probe(session, server.url(path), timeout)

    res = asyncio.run(scenario(f"/range/{SIZE}"))
    assert res.supports_range and res.total_size == SIZE and res.etag
    res = asyncio.run(scenario(f"/norange/{SIZE}"))
    assert not res.supports_range and res.total_size == SIZE
    res = asyncio.run(scenario(f"/cd/{SIZE}"))
    assert res.filename == "Quarterly Report 2026.bin"
    assert make_ssl_context() is not None


@pytest.mark.parametrize("segments", [1, 2, 4, 8, 16, 32, 64])
def test_parallel_segmented_download_is_byte_exact(server, env, segments):
    rec = env.add(server.url(f"/range/{SIZE}"), segments=segments, connections=8,
                  filename=f"seg{segments}.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert done.total_size == SIZE and done.downloaded == SIZE
    assert os.path.getsize(done.final_path) == SIZE
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)
    assert part_files(env.dest) == []
    assert done.supports_range is True
    # the file was really fetched in parallel ranges, not one stream
    assert len(server.range_requests(f"/range/{SIZE}")) >= min(segments, SIZE // (256 * 1024))


def test_auto_mode_picks_connections_and_stays_byte_exact(server, env):
    from hyperdownload.config import AUTO, AUTO_SEGMENTS
    rec = env.add(server.url(f"/range/{SIZE}"), segments=AUTO_SEGMENTS, connections=AUTO,
                  filename="auto.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)
    assert len(server.range_requests(f"/range/{SIZE}")) >= 2


def test_no_range_server_uses_single_connection(server, env):
    before = len(server.requests)
    rec = env.add(server.url(f"/norange/{SIZE}"), segments=32, filename="norange.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)
    assert done.supports_range is False
    new = server.requests[before:]
    assert all(r["range"] is None or r["range"] == "bytes=0-0" for r in new if r["path"].startswith("/norange"))
    assert len([r for r in new if r["path"].startswith("/norange") and r["range"] is None]) == 1


def test_server_that_ignores_ranges_falls_back_safely(server, env):
    rec = env.add(server.url(f"/fakerange/{SIZE}"), segments=16, filename="fake.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)
    assert done.supports_range is False


def test_connection_drops_are_retried_and_resumed(server, env):
    rec = env.add(server.url(f"/flaky/{SIZE}/3"), segments=8, connections=4, filename="flaky.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)
    # resumed requests start in the middle of a segment, not at 0 again
    assert any(r["range"] and not r["range"].endswith("-") for r in server.range_requests(f"/flaky/{SIZE}"))


def test_transient_503_is_retried(server, env):
    rec = env.add(server.url(f"/once503/{SIZE}"), segments=8, filename="busy.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)


def test_unknown_length_stream(server, env):
    rec = env.add(server.url(f"/unknown/{SIZE}"), segments=8, filename="stream.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert done.total_size == SIZE
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)


def test_redirect_is_followed(server, env):
    rec = env.add(server.url(f"/redirect/{SIZE}"), segments=8, filename="redirect.bin")
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert done.final_url.endswith(f"/range/{SIZE}")


def test_content_disposition_name_is_used_when_no_name_given(server, env):
    rec = env.add(server.url(f"/cd/{SIZE}"), segments=4)
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error
    assert os.path.basename(done.final_path) == "Quarterly Report 2026.bin"


@pytest.mark.parametrize("code,message", [
    (404, "File not found"), (403, "Access denied"), (410, "File not found"),
])
def test_expired_or_missing_links_fail_without_retry(server, env, code, message):
    before = len(server.requests)
    rec = env.add(server.url(f"/status/{code}"), filename="gone.bin")
    done = env.run(rec)
    assert done.status == Status.FAILED
    assert message in done.error
    assert len(server.requests) - before == 1  # fatal: no retries


def test_server_error_exhausts_retries(server, env):
    rec = env.add(server.url("/status/500"), filename="broken.bin")
    done = env.run(rec)
    assert done.status == Status.FAILED
    assert "Server error" in done.error and "retries" in done.error


def test_truncated_transfers_never_produce_a_file(server, env):
    rec = env.add(server.url(f"/truncate/{SIZE}"), segments=4, filename="cut.bin")
    done = env.run(rec)
    assert done.status == Status.FAILED
    assert not os.path.exists(os.path.join(env.dest, "cut.bin"))


def test_unreachable_host_fails_cleanly(env):
    rec = env.add("http://127.0.0.1:9/nothing.bin", filename="nowhere.bin")
    done = env.run(rec, timeout=60)
    assert done.status == Status.FAILED
    assert done.error


def test_sha256_verification_discards_corrupt_download(server, env):
    rec = env.add(server.url(f"/range/{SIZE}"), segments=8, filename="hash.bin", sha256="0" * 64)
    done = env.run(rec)
    assert done.status == Status.FAILED
    assert "SHA-256 mismatch" in done.error
    assert part_files(env.dest) == []
    assert not os.path.exists(os.path.join(env.dest, "hash.bin"))


def test_correct_sha256_is_accepted(server, env):
    rec = env.add(server.url(f"/range/{SIZE}"), segments=8, filename="hashok.bin",
                  sha256=digest(SIZE))
    done = env.run(rec)
    assert done.status == Status.COMPLETED, done.error


def test_pause_keeps_progress_and_resume_continues(server, env):
    size = 16 * MIB
    rec = env.add(server.url(f"/slow/{size}/0.05"), segments=8, connections=4, filename="pausable.bin")
    env.start(rec)
    deadline = time.time() + 30
    while time.time() < deadline and env.store.get(rec.id).downloaded < MIB:
        time.sleep(0.05)
    assert env.engine.pause(rec.id)
    paused = env.wait_idle(rec)
    assert paused.status == Status.PAUSED
    assert 0 < paused.downloaded < size
    assert os.path.exists(paused.part_path)
    saved = env.store.load_segments(rec.id)
    assert sum(done for *_, done in saved) == paused.downloaded

    before = len(server.requests)
    resumed = env.run(paused)
    assert resumed.status == Status.COMPLETED, resumed.error
    assert hashlib.sha256(read(resumed.final_path)).hexdigest() == digest(size)
    new_ranges = [r["range"] for r in server.requests[before:] if r["range"] not in (None, "bytes=0-0")]
    assert new_ranges, "resume must issue ranged requests"
    assert min(int(r.split("=")[1].split("-")[0]) for r in new_ranges) > 0


def test_cancel_marks_download_cancelled(server, env):
    rec = env.add(server.url(f"/slow/{16 * MIB}/0.05"), segments=8, filename="cancel.bin")
    env.start(rec)
    wait_status(env, rec, Status.DOWNLOADING)
    time.sleep(0.3)
    env.engine.cancel(rec.id)
    done = env.wait_idle(rec)
    assert done.status == Status.CANCELLED


def test_bandwidth_limit_is_respected(server, env):
    from hyperdownload.config import Settings
    settings = Settings(speed_limit_kbps=512).normalized()
    env.engine.configure(settings)
    try:
        size = 1 * MIB
        rec = env.add(server.url(f"/range/{size}"), segments=8, filename="limited.bin")
        began = time.monotonic()
        done = env.run(rec)
        elapsed = time.monotonic() - began
        assert done.status == Status.COMPLETED, done.error
        # 1 MiB at 512 KiB/s needs about 2 s; the limit must never be exceeded by much
        assert elapsed >= 1.5
    finally:
        env.engine.limiter.set_rate(0)


def test_conflict_ask_rename_keeps_existing_file(server, env):
    existing = env.dest / "clash.bin"
    existing.write_bytes(b"old data")
    rec = env.add(server.url(f"/range/{SIZE}"), segments=4, filename="clash.bin",
                  user_filename=True, conflict_policy="ask")
    env.start(rec)
    wait_status(env, rec, Status.WAITING)
    assert ("conflict", rec.id) in env.events
    env.engine.resolve_conflict(rec.id, "rename")
    done = env.wait_idle(rec)
    assert done.status == Status.COMPLETED, done.error
    assert existing.read_bytes() == b"old data"
    assert os.path.basename(done.final_path) == "clash (2).bin"
    assert hashlib.sha256(read(done.final_path)).hexdigest() == digest(SIZE)


def test_conflict_overwrite_only_after_confirmation(server, env):
    existing = env.dest / "over.bin"
    existing.write_bytes(b"old data")
    rec = env.add(server.url(f"/range/{SIZE}"), segments=4, filename="over.bin",
                  user_filename=True, conflict_policy="ask")
    env.start(rec)
    wait_status(env, rec, Status.WAITING)
    assert existing.read_bytes() == b"old data"  # nothing touched before the answer
    env.engine.resolve_conflict(rec.id, "overwrite")
    done = env.wait_idle(rec)
    assert done.status == Status.COMPLETED, done.error
    assert hashlib.sha256(read(existing)).hexdigest() == digest(SIZE)


def test_conflict_cancel_stops_without_touching_files(server, env):
    existing = env.dest / "stop.bin"
    existing.write_bytes(b"keep me")
    rec = env.add(server.url(f"/range/{SIZE}"), segments=4, filename="stop.bin",
                  user_filename=True, conflict_policy="ask")
    env.start(rec)
    wait_status(env, rec, Status.WAITING)
    env.engine.resolve_conflict(rec.id, "cancel")
    done = env.wait_idle(rec)
    assert done.status == Status.CANCELLED
    assert existing.read_bytes() == b"keep me"
    assert part_files(env.dest) == []


def test_auto_optimizer_backs_off_on_errors(env):
    from hyperdownload.models import Download
    rec = Download(url="http://x/y", dest_dir=str(env.dest), filename="o.bin")
    env.store.insert(rec)
    job = DownloadJob(rec, store=env.store, limiter=env.engine.limiter, traffic=env.engine.traffic,
                      settings=__import__("hyperdownload.engine.job", fromlist=["JobSettings"]).JobSettings(
                          max_connections=8), notify=lambda *_: None)
    from hyperdownload.engine.segments import Segment
    job.segments = [Segment(i, i * 10, i * 10 + 9) for i in range(16)]
    job._target = 4
    job._error_events = 1
    job._optimize(1_000_000, now=100.0)
    assert job._target == 2  # steps down the 1-2-4-8-... ladder
    # steady growth: connection count goes up while throughput improves by more than 10%
    job._frozen_until = 0
    job._best = 0
    job._target = 2
    job._optimize(1_000_000, now=200.0)
    job._optimize(1_500_000, now=201.0)
    assert job._target == 8  # ladder: 2 -> 4 -> 8
    # a clear drop backs off and freezes changes for a while
    job._optimize(900_000, now=202.0)
    assert job._target == 4  # one ladder step down from 8
    job._optimize(5_000_000, now=203.0)
    assert job._target == 4  # frozen
