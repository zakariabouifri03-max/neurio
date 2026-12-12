import { $, icon, initViews, overview, performanceView, allDetails, checks, costs, notices } from './views.js';
import { initRemote, remote, disconnect } from './remote.js';

const pages = {
  overview: 'Overview',
  performance: 'Performance',
  desktop: 'Remote desktop',
  costs: 'Cost monitor',
  checks: 'Hardware check',
  settings: 'Settings',
};
const defaults = { alias: '', interval: '2', quality: 'auto', unit: 'bytes' };
let settings = { ...defaults };
try {
  settings = { ...defaults, ...JSON.parse(localStorage.getItem('hc-settings')) };
} catch {
  /* private window */
}
let page, tab, sample, latency, loading, timer, toastTimer, dialogView, readNotices;
const narrow = matchMedia('(max-width: 1000px)');
const dialog = $('dialog');
const preferences = $('preferences');

function toast(text) {
  // Nested dialogs are in the browser's top layer.
  (dialog.open ? dialog : document.body).append($('toast'));
  $('toast').textContent = text;
  $('toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($('toast').hidden = true), 2400);
}

function setPreferences() {
  for (const key of Object.keys(defaults)) preferences.elements[key].value = settings[key];
  $('interval').value = settings.interval;
  $('quality').value = settings.quality;
}

function save(changes) {
  settings = { ...settings, ...changes };
  try {
    localStorage.setItem('hc-settings', JSON.stringify(settings));
  } catch {
    toast('Settings will last until this window closes.');
  }
  setPreferences();
  schedule();
  render();
}

function modal(title, view, section) {
  dialogView = view;
  $('dialog-title').textContent = title;
  $('dialog-body').hidden = !view;
  $('guide').hidden = !!view;
  if (view) $('dialog-body').innerHTML = view(sample);
  else for (const item of $('guide').children) item.open = item.id === section;
  if (view === notices) {
    readNotices = notices(sample);
    $('bell').classList.remove('unread');
  }
  dialog.showModal();
  dialog.scrollTop = 0;
}

function sidebar(open) {
  document.body.classList.toggle('menu', narrow.matches && open);
  document.body.classList.toggle('collapsed', !narrow.matches && !open);
  $('scrim').hidden = !narrow.matches || !open;
  $('toggle').setAttribute('aria-expanded', String(open));
}

function render() {
  if (page === 'overview') overview(sample, settings);
  if (page === 'performance') performanceView(tab, sample, settings);
  if (page === 'desktop') remote(sample, latency);
  if (page === 'checks') checks(sample);
  if (page === 'costs') costs(sample);
}

function route() {
  if (dialog.open) dialog.close();
  if (narrow.matches) sidebar(false);
  if (page === 'desktop') disconnect();
  [page, tab] = location.hash.slice(1).split('/');
  if (!Object.hasOwn(pages, page)) page = 'overview';
  $('title').textContent = pages[page];
  document.title = pages[page] + ' · HyperCloud PC';
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#' + page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  for (const id of Object.keys(pages)) $(id).hidden = id !== page;
  if (page === 'settings') setPreferences();
  window.scrollTo(0, 0);
  render();
}

function schedule() {
  clearTimeout(timer);
  timer = setTimeout(refresh, sample ? Number(settings.interval) * 1000 : 2000);
}

async function refresh(manual = false) {
  if (loading) return;
  loading = true;
  clearTimeout(timer);
  if (manual) $('refresh').classList.add('spin');
  const start = performance.now();
  try {
    const response = await fetch('/api/status', { cache: 'no-store', signal: AbortSignal.timeout(6500) });
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (!data.server || !data.history?.length) throw new Error();
    sample = data;
    latency = Math.round(performance.now() - start);
  } catch {
    sample = null; // Never keep stale allocation or a previous GPU's readings online.
    latency = null;
  } finally {
    loading = false;
    schedule();
  }
  $('connection').className = sample ? 'state ok' : 'state warn';
  $('connection').textContent = sample ? 'Connected' : 'Disconnected';
  $('connection').title = sample ? `Server sample: ${new Date(sample.at).toLocaleTimeString()}` : '';
  $('latency').lastElementChild.textContent = sample ? `${latency} ms` : '—';
  $('latency').firstElementChild.classList.toggle('ok', !!sample);
  $('sidebar-name').textContent = sample?.server.name || '—';
  $('live').hidden = !sample;
  $('offline').hidden = !!sample;
  const gpu = $('gpu');
  const names = sample?.gpus.map(g => g.model) || [];
  if (gpu.dataset.options !== JSON.stringify(names)) {
    gpu.dataset.options = JSON.stringify(names);
    gpu.replaceChildren(...names.map((name, i) => new Option(`${i + 1} · ${name}`, i)));
  }
  const messages = notices(sample);
  $('bell').classList.toggle('unread', messages.includes('href=') && messages !== readNotices);
  if (dialog.open && dialogView) $('dialog-body').innerHTML = dialogView(sample);
  render();
  if (manual) toast(sample ? 'Server readings refreshed' : 'Could not reach server');
}

for (const node of document.querySelectorAll('[data-icon]')) node.outerHTML = icon(node.dataset.icon);
initViews();
initRemote(refresh, toast);
setPreferences();
$('toggle').onclick = () => sidebar($('toggle').getAttribute('aria-expanded') !== 'true');
$('scrim').onclick = () => sidebar(false);
$('bell').onclick = () => modal('System notices', notices);
$('close').onclick = () => dialog.close();
dialog.onclick = event => {
  if (event.target === dialog && !dialog.matches(':hover')) dialog.close();
};
document.addEventListener('click', async event => {
  const button = event.target.closest('button,a');
  if (!button) return;
  if (button.matches('a[href^="#"]')) {
    if (dialog.open) dialog.close();
    if (narrow.matches) sidebar(false);
  }
  if (button.matches('[data-details]')) modal('System details', allDetails);
  if (button.matches('[data-guide]'))
    modal('Setup guide', null, button.dataset.guide === 'gpu' ? 'gpu-guide' : button.dataset.guide || 'agent');
  if (button.matches('.copy')) {
    try {
      await navigator.clipboard.writeText(button.previousElementSibling.textContent);
      toast('Command copied');
    } catch {
      toast('Select and copy the command manually.');
    }
  }
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !dialog.open && narrow.matches) sidebar(false);
});
$('interval').onchange = event => save({ interval: event.target.value });
$('quality').onchange = event => save({ quality: event.target.value });
$('range').onchange = $('period').onchange = $('gpu').onchange = render;
$('refresh').onanimationend = () => $('refresh').classList.remove('spin');
$('rescan').onclick = $('retry').onclick = $('refresh').onclick = () => refresh(true);
preferences.onsubmit = event => {
  event.preventDefault();
  preferences.elements.alias.value = preferences.elements.alias.value.trim();
  save(Object.fromEntries(new FormData(preferences)));
  toast('Settings saved');
};
preferences.onreset = event => {
  event.preventDefault();
  save(defaults);
  toast('Defaults restored');
};
narrow.addEventListener('change', () => sidebar(!narrow.matches));
window.addEventListener('hashchange', route);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) refresh();
});
new ResizeObserver(() => {
  if (page === 'overview' || page === 'performance') render();
}).observe($('workspace'));
sidebar(!narrow.matches);
route();
refresh();
