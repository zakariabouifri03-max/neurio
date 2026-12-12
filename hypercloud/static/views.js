import { plot } from './charts.js';

export const $ = id => document.getElementById(id);
export const icon = name => `<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#${name}"/></svg>`;
const escape = text =>
  String(text ?? '—')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
const valid = Number.isFinite;
const num = n => n.toLocaleString('en-US', { maximumFractionDigits: n < 10 ? 2 : 1 });
const percent = n => (valid(n) ? `${+n.toFixed(1)}%` : '—');
const ratio = ({ used, total } = {}) => (valid(used) && total ? (100 * used) / total : null);
const currency = (value, digits = 4) =>
  value.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: digits });
const resources = {
  cpu: { label: 'CPU', icon: 'cpu', color: '#509cff', value: p => p.cpu, percent: true },
  memory: { label: 'Memory', icon: 'memory-stick', color: '#ab83ff', value: p => p.memory },
  gpu: { label: 'GPU', icon: 'gpu', color: '#40dcb3', value: p => p.gpu[Number($('gpu').value) || 0], percent: true },
  storage: { label: 'Storage', icon: 'hard-drive', color: '#ffa65a', value: p => p.storage },
  network: { label: 'Network', icon: 'arrow-down-up', color: '#519bff' },
};
const speeds = [
  { label: 'Download', icon: 'arrow-down', color: resources.cpu.color, value: p => p.down },
  { label: 'Upload', icon: 'arrow-up', color: resources.memory.color, value: p => p.up },
];

// Decimal units: 1 GB/s is 8 Gbit/s, not 1 Gbit/s.
function size(n, suffix = 'B') {
  if (!valid(n)) return '—';
  const i = Math.min(4, Math.floor(Math.log10(Math.max(1, n)) / 3));
  return `${num(n / 1000 ** i)} ${['', 'K', 'M', 'G', 'T'][i]}${suffix}`;
}
const speed = (n, unit) => (valid(n) ? (unit === 'bits' ? size(n * 8, 'bit/s') : size(n, 'B/s')) : '—');
const used = value => `${size(value.used)} / ${size(value.total)}`;
const cpuCount = cpu => `${num(cpu.total)} vCPU${cpu.total === 1 ? '' : 's'}`;
const gpuName = gpu => (gpu ? gpu.model : 'Not detected');
const cuda = gpu => (gpu?.cuda ? `Available${gpu.cuda.api ? ` · API ${gpu.cuda.api}` : ''}` : 'Unavailable');
const temperature = gpu => (valid(gpu?.temperature) ? `${gpu.temperature} °C` : '—');
const cpuName = cpu => cpu.model?.replace(/\((?:R|TM)\)| Processor| CPU| @ .*/g, '');
const desktop = d => (d?.ready ? `XFCE · ${d.resolution.replace('x', ' × ')}` : d ? 'Not running' : 'Not attached');
function uptime(seconds) {
  const days = Math.floor(seconds / 86400),
    hours = Math.floor(seconds / 3600) % 24,
    minutes = Math.floor(seconds / 60) % 60;
  if (days) return `${days}d ${hours}h ${minutes}m`;
  if (hours) return `${hours}h ${minutes}m`;
  return `${minutes}m ${seconds % 60}s`;
}

function row(symbol, label, value, style = '') {
  return `<div class="row"><span>${icon(symbol)}${label}</span><strong class="${style}" title="${escape(value)}">${escape(value)}</strong></div>`;
}

export function initViews() {
  for (const [key, item] of Object.entries(resources)) {
    const style = `style="--accent:${item.color}"`;
    const href = `href="#performance/${key}"`;
    $('tabs').innerHTML += `<a ${style} ${href}>${icon(item.icon)}${item.label}</a>`;
    if (key === 'network') continue;
    $('metrics').innerHTML += `<a class="metric" ${style} ${href}>
      <h3><span class="icon-box">${icon(item.icon)}</span>${item.label}${icon('arrow-up-right')}</h3>
      <strong id="${key}-usage">—</strong><small id="${key}-label">—</small>
      <div id="${key}-visual" class="metric-visual" aria-hidden="true"></div></a>`;
  }
}

function metric(key, value, caption, history, unavailable) {
  const display = $(`${key}-usage`),
    graph = $(`${key}-visual`);
  display.classList.toggle('absent', !!unavailable);
  display.innerHTML = unavailable || percent(value).replace('%', '<span>%</span>');
  $(`${key}-label`).textContent = caption || '—';
  $(`${key}-label`).title = caption || '';
  if (!valid(value)) graph.innerHTML = '<div class="no-reading"></div>';
  else if (key === 'storage') graph.innerHTML = `<div class="meter"><div style="width:${value}%"></div></div>`;
  else plot(graph, history, [resources[key]], 60, null, true);
}

function rates(network, unit) {
  return speeds
    .map(
      item => `<span class="rate" style="--accent:${item.color}">${icon(item.icon)}${item.label}
    <strong>${speed(item.value(network), unit).replace(' ', ' <span>')}${valid(item.value(network)) ? '</span>' : ''}</strong></span>`,
    )
    .join('');
}

export function overview(data, settings) {
  const { server, cpu, memory, gpus, storage, history, network } = data || {};
  const gpu = gpus?.[Number($('gpu').value) || 0];
  $('workstation-name').textContent = settings.alias || 'Cloud Workstation';
  $('hostname').textContent = server?.name || '—';
  $('uptime').textContent = server ? `${uptime(server.uptime)} uptime` : '—';
  $('os').textContent = server?.os?.replace(/ \(.*\)$/, '') || '—';
  metric('cpu', cpu?.percent, cpu && cpuCount(cpu), history);
  metric('memory', ratio(memory), memory && used(memory), history);
  metric(
    'gpu',
    gpu?.percent,
    gpu ? gpu.model : data && 'No NVIDIA GPU detected',
    history,
    data && !gpu && 'Unavailable',
  );
  metric('storage', ratio(storage), storage && used(storage), history);
  $('rates').innerHTML = rates(network || {}, settings.unit);
  plot($('network-chart'), history || [], speeds, +$('range').value, n => speed(n, settings.unit));
  $('details').innerHTML = !data
    ? ''
    : row('cpu', 'Processor', cpuName(cpu)) +
      (gpu
        ? row('gpu', 'GPU model', gpu.model) +
          row('memory-stick', 'VRAM', used(gpu)) +
          row('zap', 'CUDA', cuda(gpu), gpu.cuda ? 'ok' : 'muted') +
          row('thermometer', 'Temperature', temperature(gpu))
        : row('memory-stick', 'Available RAM', size(memory.free)) +
          row('hard-drive', 'Free storage', size(storage.free)) +
          row('ethernet-port', 'Network interface', network.interface) +
          row('zap', 'CUDA', 'Unavailable', 'muted'));
}

function detailsFor(key, data) {
  if (!data) return '';
  const { cpu, memory, storage, network } = data;
  const gpu = data.gpus[Number($('gpu').value) || 0];
  switch (key) {
    case 'cpu':
      return (
        row('cpu', 'Processor', cpu.model) +
        row('layers-3', 'Allocated', cpuCount(cpu)) +
        row('activity', 'Utilization', percent(cpu.percent)) +
        row('gauge', 'Idle', percent(valid(cpu.percent) ? 100 - cpu.percent : null))
      );
    case 'memory':
    case 'storage': {
      const item = data[key];
      return (
        row(resources[key].icon, key === 'memory' ? 'Total RAM' : 'Root volume', size(item.total)) +
        row('chart-no-axes-column-increasing', 'Usage', percent(ratio(item))) +
        row('database', 'Used', size(item.used)) +
        row('circle-check', 'Available', size(item.free))
      );
    }
    case 'gpu':
      return (
        row('gpu', 'NVIDIA GPU', gpuName(gpu)) +
        row('settings-2', 'Driver', gpu?.driver) +
        row('memory-stick', 'VRAM used / total', gpu && used(gpu)) +
        row('layers-3', 'VRAM free', size(gpu?.free)) +
        row('activity', 'Utilization', percent(gpu?.percent)) +
        row('thermometer', 'Temperature', temperature(gpu)) +
        row('zap', 'CUDA', cuda(gpu), gpu?.cuda ? 'ok' : 'muted') +
        row('gauge', 'Compute capability', gpu?.cuda?.compute)
      );
    case 'network':
      return (
        row('ethernet-port', 'Interface', network.interface) +
        row(
          'cable',
          'Reported link speed',
          network.link_mbps ? size(network.link_mbps * 1e6, 'bit/s') : 'Not reported',
        )
      );
  }
}

export function performanceView(request, data, settings) {
  const key = Object.hasOwn(resources, request) ? request : 'cpu';
  const { label, percent: utilization } = resources[key];
  for (const link of $('tabs').children) link.toggleAttribute('aria-current', link.hash === '#performance/' + key);
  const missing = key === 'gpu' && data && !data.gpus.length;
  $('gpu-wrap').hidden = key !== 'gpu' || !data || data.gpus.length < 2;
  $('no-gpu').hidden = !missing;
  $('chart').hidden = $('chart-value').hidden = !!missing;
  $('chart-title').textContent = label + (key === 'network' ? ' activity' : ' usage');
  $('perf-details').innerHTML = detailsFor(key, data);
  if (missing) return;
  if (key === 'network') {
    $('chart-value').innerHTML = rates(data?.network || {}, settings.unit);
    plot($('chart'), data?.history || [], speeds, +$('period').value, n => speed(n, settings.unit));
  } else {
    const format = utilization ? percent : size;
    $('chart-value').textContent = data ? format(resources[key].value(data.history.at(-1))) : '—';
    plot($('chart'), data?.history || [], [resources[key]], +$('period').value, format);
  }
}

export function allDetails(data) {
  if (!data) return '<p>Waiting for a live server reading.</p>';
  const { server } = data;
  return (
    row('server', 'Host', server.name) +
    row('square-terminal', 'Operating system', server.os) +
    row('layers-3', 'Kernel', server.kernel) +
    row('clock', 'Uptime', uptime(server.uptime)) +
    row('monitor', 'Remote desktop', desktop(data.desktop)) +
    Object.keys(resources)
      .map(key => `<h3>${resources[key].label}</h3>${detailsFor(key, data)}`)
      .join('')
  );
}

export function checks(data) {
  if (!data) {
    $('check-list').innerHTML = '';
    return;
  }
  const { server, cpu, memory, storage, network, gpus } = data;
  const gpu = gpus[Number($('gpu').value) || 0];
  const test = (name, target, actual, meets, reason = 'Below target') => {
    const status =
      meets == null
        ? ['muted', 'circle-help', 'Unverified']
        : meets
          ? ['ok', 'circle-check', 'Pass']
          : ['warn', 'circle-alert', reason];
    return `<tr><td>${name}</td><td>${target}</td><td>${escape(actual)}</td><td><span class="badge ${status[0]}">${icon(status[1])}${status[2]}</span></td></tr>`;
  };
  $('check-list').innerHTML =
    test('Processor', '8 vCPUs', cpuCount(cpu), cpu.total >= 8) +
    test('Memory', '16 GB minimum', size(memory.total), memory.total >= 16e9) +
    test('GPU', 'NVIDIA GPU', gpuName(gpu), !!gpu, 'Not detected') +
    test('NVIDIA driver', 'Driver access', gpu?.driver, !!gpu?.driver, 'Unavailable') +
    test('CUDA', 'Usable context', cuda(gpu), !!gpu?.cuda, 'Unavailable') +
    test(
      'Compute capability',
      '7.5 or higher',
      gpu?.cuda?.compute,
      gpu?.cuda ? Number(gpu.cuda.compute) >= 7.5 : null,
    ) +
    test('Storage', '100 GB', size(storage.total), storage.total >= 1e11) +
    test('Storage type', 'SSD', 'Check provider volume', null) +
    test(
      'Peak network',
      'Up to 1 GB/s',
      network.link_mbps ? `${size(network.link_mbps * 1e6, 'bit/s')} link` : 'Check provider limits',
      null,
    ) +
    test('Operating system', 'Ubuntu LTS', server.os, /Ubuntu .*LTS/.test(server.os), 'Different OS') +
    test(
      'Desktop',
      'XFCE · 1080p capable',
      desktop(data.desktop),
      !!data.desktop?.modes.includes('1920x1080'),
      'Not ready',
    );
}

export function costs(data) {
  const cost = data?.cost;
  if (!cost) {
    $('billing').innerHTML = `<article class="panel empty"><span class="icon-box">${icon('wallet')}</span>
      <h2>${data ? 'No pricing connected' : 'Waiting for server'}</h2>
      <p>${data ? 'No provider quote was found on this server. Costs are unknown, not zero. Check your provider’s billing console for actual charges.' : 'Reconnect to see current estimates.'}</p></article>`;
    return;
  }
  const card = (label, value) => `<article class="panel"><h3>${label}</h3><strong>${value}</strong></article>`;
  $('billing').innerHTML = `<div class="grid">${card('Estimate since boot', currency(cost.since_boot, 6))}
    ${card('Compute / hour', currency(cost.hourly))}${card('Storage / month', currency(cost.storage_monthly))}</div>
    <article class="panel"><h2>${escape(cost.source)}</h2>
    <p>USD quote from ${escape(new Date(cost.quoted_at).toLocaleString())}. Estimated over ${uptime(data.server.uptime)} of system uptime, including prorated storage at 730 hours/month. Resets on reboot. Excludes previous boots, minimum charges, transfer, discounts and tax. This is not an invoice.</p></article>`;
}

export function notices(data) {
  const items = [];
  const item = (href, symbol, title, detail) =>
    items.push(`<a href="#${href}"><span class="icon-box">${icon(symbol)}</span>
    <span><strong>${title}</strong>${detail}</span>${icon('chevron-right')}</a>`);
  if (!data) item('overview', 'wifi-off', 'Connection lost', 'Waiting for a new server reading.');
  else {
    if (!data.gpus.some(g => g.cuda))
      item('performance/gpu', 'gpu', 'GPU compute unavailable', 'No NVIDIA device with a usable CUDA context.');
    if (!data.desktop?.ready)
      item('desktop', 'monitor', 'No desktop session', 'Connect a private XFCE workstation to open a desktop.');
    if (!data.cost) item('costs', 'wallet', 'Unknown server costs', 'No provider quote is connected.');
    if (ratio(data.storage) >= 90)
      item('performance/storage', 'hard-drive', 'Low disk space', 'The root filesystem is at least 90% full.');
  }
  return items.length ? `<div class="notices">${items.join('')}</div>` : '<p>No current notices.</p>';
}
