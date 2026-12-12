import { $ } from './views.js';

// noVNC is installed only on a real workstation. Use the dashboard's own tunnel.
let viewer,
  opening,
  error,
  fit = false,
  lastLatency;

function streamQuality() {
  if (!viewer) return;
  const link = navigator.connection;
  const rtt = Math.max(lastLatency || 0, link?.rtt || 0);
  const speed = link?.downlink ?? Infinity;
  let mode = $('quality').value;
  if (mode === 'auto') {
    if (link?.saveData || rtt > 250 || speed < 2) mode = 'low';
    else if (rtt < 100 && speed >= 8) mode = 'high';
  }
  // Adjust Tight encoding to path conditions. Never apply a fixed rate cap.
  const [quality, compression] = { low: [3, 7], auto: [6, 4], high: [9, 1] }[mode];
  viewer.qualityLevel = quality;
  viewer.compressionLevel = compression;
}

function setup(title, message) {
  $('remote').hidden = true;
  $('desktop-setup').hidden = $('windows').hidden = false;
  $('desktop-title').textContent = title;
  $('desktop-message').textContent = message;
}

export function disconnect() {
  opening = null;
  error = null;
  const existing = viewer;
  viewer = null;
  existing?.disconnect();
  $('viewport').replaceChildren();
  if (document.fullscreenElement === $('remote')) document.exitFullscreen();
}

async function connect() {
  const attempt = (opening = {});
  $('desktop-state').className = 'state';
  $('desktop-state').textContent = 'Connecting';
  $('remote').hidden = false;
  $('desktop-setup').hidden = $('windows').hidden = true;
  const fail = () => {
    if (attempt !== opening) return;
    disconnect();
    error = 'The display connection closed. Check the private tunnel and the HyperCloud service, then try again.';
    setup('Desktop disconnected', error);
  };
  try {
    const { default: RFB } = await import('/novnc/core/rfb.js');
    if (attempt !== opening) return;
    const url = new URL('/desktop', location.href);
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    viewer = new RFB($('viewport'), url.href);
    viewer.scaleViewport = true;
    viewer.resizeSession = fit;
    viewer.background = '#080a10';
    viewer.addEventListener('connect', () => {
      if (attempt !== opening) return;
      $('desktop-state').className = 'state ok';
      $('desktop-state').textContent = 'Desktop connected';
      streamQuality();
      viewer.focus();
    });
    viewer.addEventListener('disconnect', fail);
    viewer.addEventListener('securityfailure', fail);
  } catch {
    fail();
  }
}

export function remote(data, latency) {
  const session = data?.desktop;
  lastLatency = latency;
  if (!session?.ready) {
    disconnect();
    if (!data) setup('Waiting for server', 'A live server connection is needed to open a desktop.');
    else if (!session)
      setup(
        'Private connection required',
        'This dashboard is in monitor-only mode. To control a real Linux desktop, connect to a workstation running the private HyperCloud service.',
      );
    else setup('Desktop not running', 'Check the XFCE session, TigerVNC and noVNC installation on the server.');
    return;
  }
  if (error) return;
  const resolution = $('resolution');
  const modes = session.modes.join(',');
  if (modes !== resolution.dataset.modes) {
    resolution.dataset.modes = modes;
    resolution.replaceChildren(
      ...session.modes.map(mode => new Option(mode.replace('x', ' × '), mode)),
      new Option('Fit window', 'fit'),
    );
  }
  if (!resolution.disabled) resolution.value = fit ? 'fit' : session.resolution;
  if (!opening) connect();
  streamQuality();
}

export function initRemote(refresh, toast) {
  $('fullscreen').onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await $('remote').requestFullscreen();
    } catch {
      toast('Fullscreen is not available in this window.');
    }
  };
  $('recheck').onclick = () => {
    disconnect();
    refresh(true);
  };
  $('quality').addEventListener('change', streamQuality);
  $('resolution').onchange = async event => {
    if (!viewer) return;
    const control = event.target;
    fit = control.value === 'fit';
    viewer.resizeSession = fit;
    if (fit) return;
    control.disabled = true;
    try {
      const response = await fetch('/api/display', {
        method: 'POST',
        body: control.value,
        signal: AbortSignal.timeout(6500),
      });
      if (!response.ok) throw new Error();
      toast('Display resolution changed');
    } catch {
      toast('Server did not accept the requested resolution.');
    } finally {
      control.disabled = false;
    }
  };
}
