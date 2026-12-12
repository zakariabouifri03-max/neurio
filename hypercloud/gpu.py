"""NVIDIA telemetry. Never infer that a device exists from an instance type or plan."""

import csv
import ctypes as ct
import json
import math
import subprocess
import sys
import time
import uuid
from functools import lru_cache


# Keep the CUDA context in a short-lived process. A broken driver must not hang
# sampling or leave a primary context (and an allocation) in the desktop agent.
def cuda_devices():
    driver = ct.CDLL('libcuda.so.1')
    count, version = ct.c_int(), ct.c_int()
    if driver.cuInit(0) or driver.cuDeviceGetCount(ct.byref(count)):
        return {}
    driver.cuDriverGetVersion(ct.byref(version))
    devices = {}
    for ordinal in range(count.value):
        dev, major, minor = ct.c_int(), ct.c_int(), ct.c_int()
        uid, context = (ct.c_ubyte * 16)(), ct.c_void_p()
        if (
            driver.cuDeviceGet(ct.byref(dev), ordinal)
            or driver.cuDeviceGetUuid(ct.byref(uid), dev)
            or driver.cuDeviceComputeCapability(ct.byref(major), ct.byref(minor), dev)
        ):
            continue
        # The CUDA version printed in the nvidia-smi banner alone proves nothing.
        if driver.cuDevicePrimaryCtxRetain(ct.byref(context), dev) == 0:
            devices['GPU-' + str(uuid.UUID(bytes=bytes(uid)))] = {
                'compute': f'{major.value}.{minor.value}',
                'api': f'{version.value // 1000}.{version.value % 1000 // 10}' if version.value else None,
            }
            driver.cuDevicePrimaryCtxRelease(dev)
    return devices


@lru_cache(maxsize=1)
def probe_cuda(device_ids, interval):
    # Key by UUID set AND interval: changing GPU visibility invalidates the result.
    try:
        result = subprocess.run([sys.executable, __file__], timeout=5, check=True, capture_output=True, text=True)
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def number(text, multiplier=1, maximum=None):
    try:
        value = float(text)
    except ValueError:
        return None  # [N/A], [Not Supported], etc. are not zero.
    if math.isfinite(value) and value >= 0 and (maximum is None or value <= maximum):
        return round(value * multiplier)
    return None


def parse_devices(output):
    devices = {}
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) != 8:
            continue
        uid, name, driver, used, total, free, utilization, temp = map(str.strip, row)
        if not uid.startswith('GPU-') or not name or name.startswith('[') or name in ('N/A', 'Unknown'):
            continue
        try:
            uid = 'GPU-' + str(uuid.UUID(uid[4:]))
        except ValueError:
            continue
        devices[uid] = {
            'model': name,
            'driver': driver if driver[:1].isdigit() else None,
            'used': number(used, 2**20),
            'total': number(total, 2**20),
            'free': number(free, 2**20),
            'percent': number(utilization, maximum=100),
            'temperature': number(temp),
        }
    return devices


def read_gpus():
    fields = 'uuid,name,driver_version,memory.used,memory.total,memory.free,utilization.gpu,temperature.gpu'
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=' + fields, '--format=csv,noheader,nounits'],
            timeout=2,
            check=True,
            capture_output=True,
            text=True,
        )
        devices = parse_devices(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error):
        devices = {}
    if not devices:
        probe_cuda.cache_clear()
        return []
    # Ordinals can be reordered by CUDA_VISIBLE_DEVICES, so join by UUID only.
    accessible = probe_cuda(tuple(devices), int(time.monotonic() // 30))
    return [dict(data, cuda=accessible.get(uid)) for uid, data in devices.items()]


if __name__ == '__main__':
    try:
        print(json.dumps(cuda_devices()))
    except (OSError, AttributeError):
        print('{}')
