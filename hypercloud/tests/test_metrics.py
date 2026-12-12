import ctypes as ct
import json
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

from hypercloud import gpu, metrics


class GPU(unittest.TestCase):
    def setUp(self):
        self.uid = 'GPU-' + str(uuid.uuid4())
        self.line = self.uid + ', NVIDIA test device, 550.12, 2050, 8000, 5700, 28, [N/A]'
        gpu.probe_cuda.cache_clear()

    def test_no_device_or_unusable_driver_never_returns_a_gpu(self):
        for error in (
            FileNotFoundError(),
            subprocess.TimeoutExpired('nvidia-smi', 2),
            subprocess.CalledProcessError(1, 'nvidia-smi'),
        ):
            with patch.object(subprocess, 'run', side_effect=error):
                self.assertEqual(gpu.read_gpus(), [])
        self.assertEqual(gpu.parse_devices('No devices were found'), {})
        self.assertEqual(gpu.parse_devices(self.line.replace(self.uid, 'GPU-[Unknown Error]')), {})

    def test_metrics_with_unsupported_temperature_and_no_cuda(self):
        with patch.object(subprocess, 'run', side_effect=[Mock(stdout=self.line), Mock(stdout='{}')]):
            (device,) = gpu.read_gpus()
        self.assertEqual(device['model'], 'NVIDIA test device')
        self.assertEqual(device['driver'], '550.12')
        self.assertEqual(
            (device['used'], device['total'], device['free']), (2050 * 2**20, 8000 * 2**20, 5700 * 2**20)
        )
        self.assertEqual(device['percent'], 28)
        self.assertIsNone(device['temperature'])
        self.assertIsNone(device['cuda'])

    def test_cuda_requires_context_and_is_matched_by_uuid(self):
        other = 'GPU-' + str(uuid.uuid4())
        devices = self.line + '\n' + self.line.replace(self.uid, other).replace('[N/A]', '57')
        api = Mock()

        def assign(ref, value):
            ct.cast(ref, ct.POINTER(ct.c_int))[0] = value
            return 0

        api.cuInit.return_value = 0
        api.cuDeviceGetCount.side_effect = lambda ref: assign(ref, 1)
        api.cuDeviceGet.side_effect = lambda ref, i: assign(ref, i)
        api.cuDeviceGetUuid.side_effect = lambda ref, i: ct.memmove(ref, uuid.UUID(other[4:]).bytes, 16) and 0
        api.cuDeviceComputeCapability.side_effect = lambda a, b, i: assign(a, 8) or assign(b, 6)
        api.cuDriverGetVersion.side_effect = lambda ref: assign(ref, 12040)
        with patch.object(ct, 'CDLL', return_value=api):
            api.cuDevicePrimaryCtxRetain.return_value = 1
            self.assertEqual(gpu.cuda_devices(), {})
            api.cuDevicePrimaryCtxRetain.return_value = 0
            result = gpu.cuda_devices()
        api.cuDevicePrimaryCtxRelease.assert_called_once()
        with patch.object(
            subprocess,
            'run',
            side_effect=[
                Mock(stdout=devices),
                Mock(stdout=json.dumps(result)),
                Mock(stdout='No devices were found'),
            ],
        ):
            first, second = gpu.read_gpus()
            self.assertIsNone(first['cuda'])
            self.assertEqual(second['cuda'], {'api': '12.4', 'compute': '8.6'})
            self.assertEqual(second['temperature'], 57)
            self.assertEqual(gpu.read_gpus(), [])  # never reuse a vanished GPU


class Resources(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_interface_rates_resets_and_baselines(self):
        start = ('test', 12, 35, 6)
        rates = metrics.network_rates(start, ('test', 2012, 1035, 8))
        self.assertEqual((rates['down'], rates['up']), (1000, 500))
        for new in [None, ('test', 0, 0, 8), ('other', 500, 900, 9), start]:
            self.assertIsNone(metrics.network_rates(start, new)['down'])
        self.assertIsNone(metrics.network_rates(None, start)['up'])

    def test_cgroup_limits(self):
        for name, value in [
            ('cpu.max', '50000 100000'),
            ('cpu.stat', 'usage_usec 850000'),
            ('memory.max', '100000'),
            ('memory.current', '40000'),
            ('memory.stat', 'inactive_file 10000'),
        ]:
            (self.path / name).write_text(value)
        self.assertEqual(metrics.cpu_counters(self.path)[:2], (0.5, 0.85))
        self.assertEqual(metrics.memory(self.path), {'total': 100000, 'free': 70000, 'used': 30000})

    def test_unpriced_or_corrupt_is_not_free(self):
        path = self.path / 'pricing.json'
        self.assertIsNone(metrics.estimate_cost(100, path))
        rates = {'source': 'test', 'quoted_at': 'test', 'hourly': '1.50', 'storage_monthly': '7.30'}
        path.write_text(json.dumps(rates))
        self.assertAlmostEqual(metrics.estimate_cost(7200, path)['since_boot'], 3.02)
        for bad in ['NaN', -1, 0, None]:
            path.write_text(json.dumps(dict(rates, hourly=bad)))
            self.assertIsNone(metrics.estimate_cost(100, path))
