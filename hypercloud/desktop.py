"""One local TigerVNC session. No client-supplied paths or network destinations."""

import asyncio
import re
import subprocess
from pathlib import Path

from aiohttp import WSMsgType, web

NOVNC = Path('/usr/share/novnc')


def display_modes(output):
    name, current, sizes = None, None, []
    for line in output.splitlines():
        if not line.startswith(' '):
            if name:
                break
            match = re.match(r'(VNC-?\d+) connected (?:primary )?(\d+x\d+)\+', line)
            if match:
                name, current = match.groups()
        elif name:
            mode = re.match(r'\s+(\d+x\d+)\s', line)
            if mode:
                sizes.append(mode[1])
    return name, current, list(dict.fromkeys(sizes))


class Desktop:
    def __init__(self, socket_path):
        self.socket = socket_path

    def query(self):
        if self.socket.is_socket() and (NOVNC / 'core/rfb.js').is_file():
            try:
                status = subprocess.check_output(
                    ['xrandr', '--current'], text=True, stderr=subprocess.DEVNULL, timeout=2
                )
                return display_modes(status)
            except (OSError, subprocess.SubprocessError):
                pass
        return None, None, []

    def status(self):
        name, current, modes = self.query()
        return {'ready': bool(name), 'resolution': current, 'modes': modes}

    async def resize(self, request):
        name, _, modes = await asyncio.to_thread(self.query)
        mode = await request.text()
        if not name or mode not in modes:
            raise web.HTTPBadRequest(text='Unsupported display mode')
        try:
            await asyncio.to_thread(
                subprocess.run,
                ['xrandr', '--output', name, '--mode', mode],
                check=True,
                timeout=3,
                capture_output=True,
            )
        except (OSError, subprocess.SubprocessError):
            raise web.HTTPConflict(text='Display mode change failed')
        actual = await asyncio.to_thread(self.status)
        if actual['resolution'] != mode:
            raise web.HTTPConflict(text='Display did not accept this mode')
        return web.json_response(actual)

    async def connect(self, request):
        ws = web.WebSocketResponse(protocols=('binary',), compress=False, heartbeat=30)
        if not ws.can_prepare(request).ok:
            raise web.HTTPBadRequest()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_unix_connection(self.socket), 3)
        except (TimeoutError, OSError):
            raise web.HTTPServiceUnavailable(text='Desktop not running')

        async def from_server():
            while data := await reader.read(65536):
                await ws.send_bytes(data)

        async def from_client():
            async for message in ws:
                if message.type != WSMsgType.BINARY:
                    break
                writer.write(message.data)
                await writer.drain()

        tasks = []
        try:
            await ws.prepare(request)
            tasks = [asyncio.create_task(from_server()), asyncio.create_task(from_client())]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            writer.close()
            await ws.close()
        return ws
