"""Linux resource counters, measured in bytes, seconds and percent."""

import json
import math
import os
import platform
import shutil
import socket
import time
from pathlib import Path

from .gpu import read_gpus

RATES = Path('/etc/hypercloud/pricing.json')


def text(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ''


def cgroup_dir():
    # cgroup v2: a container may see the node's entire /proc/meminfo and /proc/stat.
    root = Path('/sys/fs/cgroup')
    for line in text('/proc/self/cgroup').splitlines():
        if line.startswith('0::/'):
            path = (root / line[4:]).resolve()
            if path.is_relative_to(root) and path.is_dir():
                return path
    return root


def counters(path):
    fields = {}
    for line in text(path).splitlines():
        words = line.split()
        if len(words) >= 2 and words[1].isdigit():
            fields[words[0].rstrip(':')] = int(words[1])
    return fields


def memory(cgroup):
    info = counters('/proc/meminfo')
    total = info['MemTotal'] * 1024
    available = info['MemAvailable'] * 1024
    limit = text(cgroup / 'memory.max')
    if limit.isdigit() and 0 < int(limit) <= total:
        total = int(limit)
        current = text(cgroup / 'memory.current')
        if not current.isdigit():
            return {'total': total, 'free': None, 'used': None}
        # Like container stats, subtract reclaimable inactive file cache.
        cache = counters(cgroup / 'memory.stat').get('inactive_file', 0)
        available = max(0, min(available, total - max(0, int(current) - cache)))
    return {'total': total, 'free': available, 'used': total - available}


def cpu_counters(cgroup):
    allowed = os.sched_getaffinity(0)
    count = len(allowed)
    quota = text(cgroup / 'cpu.max').split()
    if len(quota) == 2 and quota[0].isdigit():
        count = min(count, int(quota[0]) / int(quota[1]))
        usage = counters(cgroup / 'cpu.stat').get('usage_usec')
        if usage is not None:
            return count, usage / 1e6, time.monotonic() * count
    busy = total = 0
    for line in text('/proc/stat').splitlines():
        if not line.startswith('cpu'):
            break
        name, *fields = line.split()
        if name == 'cpu' or int(name[3:]) not in allowed:
            continue
        # Guest time is already included in user/nice. Exclude idle and iowait.
        ticks = list(map(int, fields[:8]))
        total += sum(ticks)
        busy += sum(ticks) - ticks[3] - ticks[4]
    return count, busy, total


def network_counters():
    interfaces = {}
    for line in text('/proc/net/dev').splitlines()[2:]:
        name, values = line.split(':', 1)
        fields = values.split()
        if name.strip() != 'lo':
            interfaces[name.strip()] = int(fields[0]), int(fields[8])
    # Use the lowest-metric default interface, not a sum of bridges + devices.
    routes = [
        row
        for row in map(str.split, text('/proc/net/route').splitlines()[1:])
        if len(row) >= 8 and row[1] == '00000000' and row[0] in interfaces
    ]
    if routes:
        name = min(routes, key=lambda row: int(row[6]))[0]
    elif len(interfaces) == 1:
        name = next(iter(interfaces))
    else:
        return None
    return name, *interfaces[name], time.monotonic()


def network_rates(previous, current):
    name = current[0] if current else None
    down = up = None
    if previous and current and name == previous[0] and current[3] > previous[3]:
        elapsed = current[3] - previous[3]
        if current[1] >= previous[1] and current[2] >= previous[2]:
            down, up = (round((current[i] - previous[i]) / elapsed, 2) for i in (1, 2))
    speed = text(f'/sys/class/net/{name}/speed') if name else ''
    return {
        'interface': name,
        'down': down,
        'up': up,
        'link_mbps': int(speed) if speed.isdigit() and int(speed) > 0 else None,
    }


def estimate_cost(uptime, path=RATES):
    """Price-list estimate for this boot only, not an invoice or a lifetime total."""
    try:
        quote = json.loads(path.read_text())
        hourly, monthly = float(quote['hourly']), float(quote['storage_monthly'])
        if not all(math.isfinite(n) and n > 0 for n in (hourly, monthly)):
            return None
        return {
            'source': str(quote['source']),
            'quoted_at': str(quote['quoted_at']),
            'hourly': hourly,
            'storage_monthly': monthly,
            'since_boot': (hourly + monthly / 730) * uptime / 3600,
        }
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None


class Sampler:
    def __init__(self):
        self.group = cgroup_dir()
        self.os_name = platform.freedesktop_os_release().get('PRETTY_NAME')
        self.model = next(
            (s.split(':', 1)[1].strip() for s in text('/proc/cpuinfo').splitlines() if s.startswith('model name')),
            None,
        )
        self.cpu = cpu_counters(self.group)
        self.net = network_counters()

    def sample(self):
        new_cpu = cpu_counters(self.group)
        count, busy, total = new_cpu
        percent = None
        if count == self.cpu[0] and total > self.cpu[2] and busy >= self.cpu[1]:
            percent = min(100, round(100 * (busy - self.cpu[1]) / (total - self.cpu[2]), 2))
        self.cpu = new_cpu
        net = network_counters()
        network = network_rates(self.net, net)
        self.net = net
        uptime = int(float(text('/proc/uptime').split()[0]))
        return {
            'at': round(time.time() * 1000),
            'server': {
                'name': socket.gethostname(),
                'os': self.os_name,
                'kernel': platform.release(),
                'uptime': uptime,
            },
            'cpu': {'model': self.model, 'total': count, 'percent': percent},
            'memory': memory(self.group),
            'storage': shutil.disk_usage('/')._asdict(),
            'network': network,
            'gpus': read_gpus(),
            'cost': estimate_cost(uptime),
        }


def chart_point(sample):
    return {
        'at': sample['at'],
        'cpu': sample['cpu']['percent'],
        'memory': sample['memory']['used'],
        'storage': sample['storage']['used'],
        'gpu': [g['percent'] for g in sample['gpus']],
        'down': sample['network']['down'],
        'up': sample['network']['up'],
    }
