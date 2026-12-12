"""Serve the Windows dashboard, rolling metrics and optional private desktop."""

import argparse
import asyncio
import logging
import os
import time
from collections import deque
from contextlib import suppress
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web

from .desktop import NOVNC, Desktop
from .metrics import Sampler, chart_point

ROOT = Path(__file__).parent
PERIOD = 2


def private_hosts():
    hosts = {'localhost', '127.0.0.1', '::1'}
    if os.getenv('CODESPACE_NAME') and os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN'):
        hosts.add(f'{os.environ["CODESPACE_NAME"]}-6080.{os.environ["GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"]}')
    return hosts


def make_app(desktop=None):
    latest = None
    history = deque(maxlen=301)  # Ten minutes, in memory only.
    hosts = private_hosts()

    @web.middleware
    async def protect(request, handler):
        if desktop:
            # SSH / private port forwarding is the access boundary. Reject DNS
            # rebinding and cross-site requests to the private VNC/control routes.
            if urlsplit('//' + request.host).hostname not in hosts:
                raise web.HTTPForbidden()
            if request.path in ('/desktop', '/api/display'):
                origin = urlsplit(request.headers.get('Origin', ''))
                if origin.scheme not in ('https', 'http') or origin.netloc != request.host:
                    raise web.HTTPForbidden()
        response = await handler(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if desktop:
            response.headers['X-Frame-Options'] = 'DENY'
        return response

    async def collect(app):
        sampler = Sampler()
        ready = asyncio.Event()

        async def poll():
            nonlocal latest
            while True:
                start = time.monotonic()
                try:
                    sample = await asyncio.to_thread(sampler.sample)
                    sample['desktop'] = await asyncio.to_thread(desktop.status) if desktop else None
                    history.append(chart_point(sample))
                    latest = sample
                except Exception:
                    latest = None
                    logging.getLogger(__name__).exception('Workstation measurement failed')
                ready.set()
                await asyncio.sleep(max(0.1, PERIOD - (time.monotonic() - start)))

        await asyncio.sleep(0.2)  # A real baseline interval for the first CPU/network deltas.
        job = asyncio.create_task(poll())
        try:
            await ready.wait()
            yield
        finally:
            job.cancel()
            with suppress(asyncio.CancelledError):
                await job

    async def status(request):
        if latest is None or time.time() * 1000 - latest['at'] > 10000:
            raise web.HTTPServiceUnavailable(text='No current sample')
        response = web.json_response({**latest, 'history': list(history)})
        response.enable_compression()
        return response

    async def index(request):
        return web.FileResponse(ROOT / 'static/index.html')

    async def windows(request):
        name = request.path.lstrip('/')  # Only whitelisted routes below reach this.
        return web.FileResponse(
            ROOT / 'windows' / name,
            headers={'Content-Disposition': f'attachment; filename="{name}"'},
        )

    app = web.Application(middlewares=[protect], client_max_size=1024)
    app.cleanup_ctx.append(collect)
    app.router.add_get('/', index)
    app.router.add_get('/api/status', status)
    app.router.add_get('/HyperCloud.ps1', windows)
    app.router.add_get('/Setup-Wizard.ps1', windows)
    app.router.add_static('/static', ROOT / 'static')
    if desktop:
        app.router.add_post('/api/display', desktop.resize)
        app.router.add_get('/desktop', desktop.connect)
        if NOVNC.is_dir():
            app.router.add_static('/novnc', NOVNC)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preview', action='store_true', help='public read-only metrics; no remote control')
    mode.add_argument('--desktop', type=Path, metavar='SOCKET', help='private TigerVNC Unix socket')
    args = parser.parse_args()
    session = Desktop(args.desktop) if args.desktop else None
    web.run_app(
        make_app(session),
        host='0.0.0.0' if args.preview else '127.0.0.1',
        port=6080,
        access_log=None,
        shutdown_timeout=3,
    )


if __name__ == '__main__':
    main()
