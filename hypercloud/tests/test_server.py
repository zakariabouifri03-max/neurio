import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from aiohttp import WSMsgType
from aiohttp.test_utils import TestClient, TestServer

from hypercloud.desktop import Desktop, display_modes
from hypercloud.server import make_app


class Display(unittest.TestCase):
    def test_modes_are_measured_and_restricted_to_the_vnc_output(self):
        sample = """Screen 0: current 1920 x 1080
VNC-0 connected primary 1920x1080+0+0 (normal)
   1920x1080     60.00*+
   1280x720      60.00
HDMI-1 connected 640x480+0+0 (normal)
   640x480       60.00
"""
        self.assertEqual(display_modes(sample), ('VNC-0', '1920x1080', ['1920x1080', '1280x720']))
        self.assertEqual(display_modes('no display'), (None, None, []))


class Server(unittest.IsolatedAsyncioTestCase):
    async def client(self, session=None):
        app = make_app(session)
        client = TestClient(TestServer(app))
        await client.start_server()
        self.addAsyncCleanup(client.close)
        return client

    async def test_monitor_has_no_control_or_provisioning_routes(self):
        with patch('hypercloud.metrics.read_gpus', return_value=[]):
            client = await self.client()
            index = await client.get('/')
            self.assertIn('HyperCloud PC', await index.text())
            self.assertEqual((await client.get('/HyperCloud.ps1')).status, 200)
            wizard = await client.get('/Setup-Wizard.ps1')
            self.assertEqual(wizard.status, 200)
            self.assertIn('Setup-Wizard.ps1', wizard.headers['Content-Disposition'])
            self.assertIn('Setup-Wizard', await wizard.text())
            for path in ['/desktop', '/api/display', '/api/provision']:
                self.assertEqual((await client.post(path)).status, 404)
            response = await client.get('/api/status')
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            metrics = await response.json()
            self.assertIsNone(metrics['desktop'])
            self.assertEqual(metrics['gpus'], [])
            self.assertEqual(metrics['history'][-1]['at'], metrics['at'])
            self.assertTrue(metrics['memory']['total'] > 0)
            self.assertIn('down', metrics['network'])
            with patch('hypercloud.server.time', Mock(time=lambda: time.time() + 60)):
                self.assertEqual((await client.get('/api/status')).status, 503)

    async def test_private_controls_validate_origin_and_resolution(self):
        session = Desktop(Path('/unused'))
        with patch.object(session, 'query', return_value=('VNC-0', '1920x1080', ['1920x1080'])):
            client = await self.client(session)
            self.assertEqual((await client.get('/desktop')).status, 403)
            denied = await client.post('/api/display', headers={'Origin': 'https://other.invalid'})
            self.assertEqual(denied.status, 403)
            headers = {'Origin': str(client.make_url('/').origin())}
            unsupported = await client.post('/api/display', headers=headers, data='1234x9999')
            self.assertEqual(unsupported.status, 400)
            with patch('hypercloud.desktop.subprocess.run') as run:
                response = await client.post('/api/display', headers=headers, data='1920x1080')
                self.assertEqual((await response.json())['resolution'], '1920x1080')
                self.assertEqual(run.call_args.args[0], ['xrandr', '--output', 'VNC-0', '--mode', '1920x1080'])

    async def test_binary_websocket_round_trip_on_private_unix_socket(self):
        async def echo(reader, writer):
            writer.write(await reader.readexactly(3))
            await writer.drain()
            writer.close()

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'display.sock'
            async with await asyncio.start_unix_server(echo, path):
                client = await self.client(Desktop(path))
                async with client.ws_connect('/desktop', origin=str(client.make_url('/').origin())) as ws:
                    await ws.send_bytes(b'RFB')
                    result = await ws.receive(timeout=2)
                    self.assertEqual(result.type, WSMsgType.BINARY)
                    self.assertEqual(result.data, b'RFB')
