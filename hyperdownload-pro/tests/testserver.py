"""A real local HTTP server used to exercise the download engine end to end.

It behaves like a normal file host: byte-range support, ETags, Content-Disposition, redirects,
and it can simulate the failures the engine must survive (dropped connections, truncated bodies,
HTTP errors, servers that ignore Range requests, chunked responses without a length).
"""
from __future__ import annotations

import asyncio
import random
import re
import threading
from collections import defaultdict
from functools import lru_cache

from aiohttp import web

_RANGE = re.compile(r"^bytes=(\d+)-(\d*)$")


@lru_cache(maxsize=16)
def payload(size: int) -> bytes:
    """Deterministic pseudo-random content, so every byte offset is distinguishable."""
    return random.Random(size).randbytes(size)


class TestServer:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self._kills: dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._runner: web.AppRunner | None = None
        self.base = ""

    # ------------------------------------------------------------ lifecycle
    def start(self) -> "TestServer":
        ready = threading.Event()
        self._loop = asyncio.new_event_loop()

        def run() -> None:
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._setup())
            ready.set()
            self._loop.run_forever()

        threading.Thread(target=run, daemon=True, name="test-server").start()
        ready.wait(10)
        return self

    async def _setup(self) -> None:
        app = web.Application()
        app.router.add_get("/range/{size}", self._range)
        app.router.add_get("/norange/{size}", self._norange)
        app.router.add_get("/fakerange/{size}", self._fakerange)
        app.router.add_get("/flaky/{size}/{kills}", self._flaky)
        app.router.add_get("/status/{code}", self._status)
        app.router.add_get("/unknown/{size}", self._unknown)
        app.router.add_get("/slow/{size}/{delay}", self._slow)
        app.router.add_get("/truncate/{size}", self._truncate)
        app.router.add_get("/redirect/{size}", self._redirect)
        app.router.add_get("/cd/{size}", self._content_disposition)
        app.router.add_get("/once503/{size}", self._once503)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]  # noqa: SLF001 - test helper
        self.base = f"http://127.0.0.1:{port}"

    def stop(self) -> None:
        if self._loop is None:
            return

        async def shutdown() -> None:
            if self._runner is not None:
                await self._runner.cleanup()

        asyncio.run_coroutine_threadsafe(shutdown(), self._loop).result(10)
        self._loop.call_soon_threadsafe(self._loop.stop)

    def url(self, path: str) -> str:
        return f"{self.base}{path}"

    def range_requests(self, path_prefix: str = "") -> list[dict]:
        with self._lock:
            return [r for r in self.requests
                    if r["path"].startswith(path_prefix) and r["range"] not in (None, "bytes=0-0")]

    # ------------------------------------------------------------- helpers
    def _log(self, request: web.Request) -> None:
        with self._lock:
            self.requests.append({"path": request.path, "range": request.headers.get("Range")})

    async def _send(self, request, data: bytes, status: int, headers: dict, *,
                    chunked: bool = False, delay: float = 0.0, cut_after: int | None = None):
        resp = web.StreamResponse(status=status, headers=headers)
        if chunked:
            resp.enable_chunked_encoding()
        else:
            resp.content_length = len(data)
        await resp.prepare(request)
        sent = 0
        view = memoryview(data)
        step = 64 * 1024
        while sent < len(data):
            if cut_after is not None and sent >= cut_after:
                request.transport.close()
                return resp
            piece = view[sent:sent + step]
            await resp.write(bytes(piece))
            sent += len(piece)
            if delay:
                await asyncio.sleep(delay)
        await resp.write_eof()
        return resp

    def _range_response(self, request, size: int, *, ranges: bool = True):
        rng = request.headers.get("Range")
        headers = {"ETag": f'"{size}-v1"', "Last-Modified": "Wed, 01 Jan 2025 00:00:00 GMT"}
        if ranges:
            headers["Accept-Ranges"] = "bytes"
        data = payload(size)
        if rng and ranges:
            match = _RANGE.match(rng)
            if not match:
                return 416, {"Content-Range": f"bytes */{size}"}, b""
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else size - 1
            if start >= size:
                return 416, {"Content-Range": f"bytes */{size}"}, b""
            end = min(end, size - 1)
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            return 206, headers, data[start:end + 1]
        return 200, headers, data

    # ------------------------------------------------------------ handlers
    async def _range(self, request):
        self._log(request)
        status, headers, body = self._range_response(request, int(request.match_info["size"]))
        return await self._send(request, body, status, headers)

    async def _norange(self, request):
        self._log(request)
        _, headers, body = self._range_response(request, int(request.match_info["size"]),
                                                ranges=False)
        return await self._send(request, body, 200, headers)

    async def _fakerange(self, request):
        """Advertises ranges and answers the probe correctly, then ignores later Range headers."""
        self._log(request)
        rng = request.headers.get("Range")
        size = int(request.match_info["size"])
        if rng == "bytes=0-0":
            status, headers, body = self._range_response(request, size)
            return await self._send(request, body, status, headers)
        _, headers, body = self._range_response(request, size, ranges=False)
        headers["Accept-Ranges"] = "bytes"
        return await self._send(request, body, 200, headers)

    async def _flaky(self, request):
        self._log(request)
        size, kills = int(request.match_info["size"]), int(request.match_info["kills"])
        status, headers, body = self._range_response(request, size)
        cut = None
        if request.headers.get("Range") != "bytes=0-0":
            with self._lock:
                self._kills[request.path] += 1
                if self._kills[request.path] <= kills:
                    cut = len(body) // 2
        return await self._send(request, body, status, headers, cut_after=cut)

    async def _truncate(self, request):
        """Always declares the full length but drops the connection halfway."""
        self._log(request)
        size = int(request.match_info["size"])
        status, headers, body = self._range_response(request, size)
        cut = None if request.headers.get("Range") == "bytes=0-0" else len(body) // 2
        return await self._send(request, body, status, headers, cut_after=cut)

    async def _status(self, request):
        self._log(request)
        code = int(request.match_info["code"])
        return web.Response(status=code, text=f"simulated {code}")

    async def _once503(self, request):
        self._log(request)
        size = int(request.match_info["size"])
        key = f"503:{request.path}"
        with self._lock:
            first = self._kills[key] == 0
            self._kills[key] += 1
        if first and request.headers.get("Range") != "bytes=0-0":
            return web.Response(status=503, headers={"Retry-After": "0"}, text="busy")
        status, headers, body = self._range_response(request, size)
        return await self._send(request, body, status, headers)

    async def _unknown(self, request):
        self._log(request)
        size = int(request.match_info["size"])
        _, headers, body = self._range_response(request, size, ranges=False)
        return await self._send(request, body, 200, headers, chunked=True)

    async def _slow(self, request):
        self._log(request)
        size, delay = int(request.match_info["size"]), float(request.match_info["delay"])
        status, headers, body = self._range_response(request, size)
        return await self._send(request, body, status, headers, delay=delay)

    async def _redirect(self, request):
        self._log(request)
        raise web.HTTPFound(f"/range/{request.match_info['size']}")

    async def _content_disposition(self, request):
        self._log(request)
        size = int(request.match_info["size"])
        status, headers, body = self._range_response(request, size)
        headers["Content-Disposition"] = "attachment; filename*=UTF-8''Quarterly%20Report%202026.bin"
        return await self._send(request, body, status, headers)
