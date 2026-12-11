"""Compare download throughput for 1, 8 and 64 connections on a local test server.

Usage: python scripts/benchmark.py [--size-mb 64]

The server runs on this computer, so the numbers show engine overhead and parallelism on this
machine only. They say nothing about a real internet connection, where the link and the server
set the limit.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiohttp import web  # noqa: E402

from hyperdownload.config import AUTO, Settings  # noqa: E402
from hyperdownload.db import Store  # noqa: E402
from hyperdownload.engine.service import EngineService  # noqa: E402
from hyperdownload.models import Download, Status  # noqa: E402


def make_server(data: bytes):
    import asyncio

    async def ranged(request):
        header = request.headers.get("Range", "")
        if not header.startswith("bytes="):
            return web.Response(body=data)
        start_s, _, end_s = header[6:].partition("-")
        start = int(start_s)
        end = min(int(end_s) if end_s else len(data) - 1, len(data) - 1)
        return web.Response(status=206, body=data[start:end + 1], headers={
            "Content-Range": f"bytes {start}-{end}/{len(data)}", "Accept-Ranges": "bytes"})

    loop = asyncio.new_event_loop()
    ready = threading.Event()
    holder: dict = {}

    def run():
        asyncio.set_event_loop(loop)
        app = web.Application()
        app.router.add_get("/file.bin", ranged)
        runner = web.AppRunner(app, access_log=None)
        loop.run_until_complete(runner.setup())
        site = web.TCPSite(runner, "127.0.0.1", 0)
        loop.run_until_complete(site.start())
        holder["port"] = site._server.sockets[0].getsockname()[1]  # noqa: SLF001
        holder["runner"] = runner
        ready.set()
        loop.run_forever()

    threading.Thread(target=run, daemon=True).start()
    ready.wait(10)
    return holder["port"], loop, holder["runner"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--size-mb", type=int, default=64)
    args = parser.parse_args()
    size = args.size_mb * 1024 * 1024
    data = bytes((i * 7919) & 0xFF for i in range(size))
    expected = hashlib.sha256(data).hexdigest()
    port, loop, runner = make_server(data)
    work = Path(tempfile.mkdtemp(prefix="hd-bench-"))
    store = Store(work / "bench.db")
    done: dict[int, threading.Event] = {}
    service = EngineService(store, lambda kind, rid: done[rid].set()
                            if kind == "finished" and rid in done else None, backoff_base=0.05)
    service.configure(Settings(download_dir=str(work)).normalized())
    service.start()
    print(f"Local test server, {args.size_mb} MB file, SHA-256 checked for every run")
    print(f"{'case':<28}{'connections':>12}{'seconds':>10}{'MB/s':>10}")
    try:
        cases = [("single connection", "/file.bin", 1, 1),
                 ("8 connections", "/file.bin", 8, 8),
                 ("64 connections", "/file.bin", 64, 64),
                 ("auto (Smart Boost)", "/file.bin", AUTO, AUTO)]
        for n, (label, path, conns, segs) in enumerate(cases):
            rec = Download(url=f"http://127.0.0.1:{port}{path}", dest_dir=str(work),
                           filename=f"run{n}.bin", user_filename=True, segments_count=segs or 64,
                           max_connections=conns, conflict_policy="rename", status=Status.QUEUED)
            rec.id = store.insert(rec)
            done[rec.id] = threading.Event()
            start = time.monotonic()
            service.start_job(rec)
            done[rec.id].wait(600)
            elapsed = time.monotonic() - start
            final = store.get(rec.id)
            ok = final.status == Status.COMPLETED and final.final_path and \
                hashlib.sha256(Path(final.final_path).read_bytes()).hexdigest() == expected
            label_c = "auto" if conns == AUTO else str(conns)
            if not ok:
                print(f"{label:<28}{label_c:>12}   FAILED: {final.error if final else 'no result'}")
                continue
            print(f"{label:<28}{label_c:>12}{elapsed:>10.2f}{size / elapsed / 1048576:>10.1f}")
    finally:
        service.shutdown(timeout=10)
        asyncio.run_coroutine_threadsafe(runner.cleanup(), loop).result(10)
        loop.call_soon_threadsafe(loop.stop)
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
