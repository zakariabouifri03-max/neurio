// The only points drawn are samples from the agent. A missing measurement breaks a line.
const fixed = n => n.toFixed(2);
const finite = Number.isFinite;

function lines(points, x, y, bottom, color, id, mini) {
  let path = '',
    area = '',
    last,
    first;
  for (const point of points) {
    if (!finite(point.value) || (last && point.at - last.at > 6500)) {
      if (last) area += `L${x(last)} ${bottom}L${x(first)} ${bottom}Z`;
      last = null;
      if (!finite(point.value)) continue;
    }
    const target = `${x(point)} ${y(point.value)}`;
    if (!last) first = point;
    const half = last && fixed((Number(x(last)) + Number(x(point))) / 2);
    const seg = last ? `C${half} ${y(last.value)} ${half} ${y(point.value)} ${target}` : `M${target}`;
    path += seg;
    area += seg;
    last = point;
  }
  if (!last) return '';
  area += `L${x(last)} ${bottom}L${x(first)} ${bottom}Z`;
  return `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="${color}" stop-opacity="${mini ? 0.32 : 0.22}"/>
    <stop offset="1" stop-color="${color}" stop-opacity=".01"/>
  </linearGradient></defs>
  <path d="${area}" fill="url(#${id})"/>
  <path d="${path}" fill="none" stroke="${color}" stroke-width="${mini ? 1.85 : 2}" stroke-linejoin="round"/>`;
}

export function plot(element, samples, series, seconds, format, mini = false) {
  const width = element.clientWidth;
  const height = mini ? 46 : element.clientHeight;
  if (!width || !height) return;
  const end = samples.at(-1)?.at || 0;
  const rows = samples.filter(p => p.at >= end - seconds * 1000);
  const start = mini && rows.length > 1 ? rows[0].at : end - seconds * 1000;
  const sets = series.map(item => rows.map(p => ({ at: p.at, value: item.value(p) })));
  const values = sets
    .flat()
    .map(p => p.value)
    .filter(finite);
  const low = Math.min(...values),
    high = Math.max(...values);
  let min = 0,
    max = 1;
  if (values.length) {
    if (mini) {
      const span = high - low || high * 0.05 || 1;
      min = Math.max(0, low - span * 0.19);
      max = high + span * 0.16;
    } else if (high > 0) {
      const magnitude = 10 ** Math.floor(Math.log10(high / 4));
      max = Math.ceil(high / (4 * magnitude)) * 4 * magnitude;
      if (series[0].percent) max = Math.min(100, max);
    }
  }
  const left = mini ? 0 : Math.max(...[1, 2, 3, 4].map(i => format((i * max) / 4).length)) * 6.8 + 12;
  const right = mini ? width : width - 12;
  const top = mini ? 4 : 9;
  const bottom = mini ? height - 3 : height - 27;
  const x = p => fixed(left + ((p.at - start) / (end - start || 1)) * (right - left));
  const y = value => fixed(bottom - ((value - min) / (max - min)) * (bottom - top));
  let svg = '';
  if (!mini) {
    for (let i = 0; i < 5; i++) {
      const n = (i * max) / 4;
      svg += `<text x="0" y="${y(n)}" dy=".32em">${format(n)}</text>
        <path d="M${left} ${y(n)}H${right}" stroke="#2a3240" ${i ? 'stroke-dasharray="3 4"' : ''}/>`;
    }
    const steps = width < 450 ? 4 : 6;
    for (let i = steps; i >= 0; i--) {
      const s = (seconds * i) / steps;
      const label = s === 0 ? 'Now' : s >= 60 ? `${+(s / 60).toFixed(1)}m` : `${s}s`;
      svg += `<text x="${x({ at: end - s * 1000 })}" text-anchor="middle" y="${height - 3}">${label}</text>`;
    }
  }
  series.forEach(({ color }, i) => {
    svg += lines(sets[i], x, y, mini ? height : bottom, color, `${element.id}-${i}`, mini);
  });
  element.innerHTML = `<svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">${svg}<g></g></svg>`;
  if (mini || !rows.length) return;
  const cursor = element.querySelector('g');
  const tip = document.createElement('div');
  tip.className = 'tip';
  tip.hidden = true;
  element.append(tip);
  element.onpointermove = event => {
    const px = event.clientX - element.getBoundingClientRect().left;
    const point = rows.reduce((a, b) => (Math.abs(x(a) - px) < Math.abs(x(b) - px) ? a : b));
    const time = new Date(point.at).toLocaleTimeString();
    cursor.innerHTML = `<path d="M${x(point)} ${top}V${bottom}" stroke="#667489" stroke-dasharray="4 4"/>`;
    tip.textContent = time;
    for (const item of series) {
      const n = item.value(point);
      if (!finite(n)) continue;
      cursor.innerHTML += `<circle cx="${x(point)}" cy="${y(n)}" r="4" fill="${item.color}" stroke="#11151e" stroke-width="2"/>`;
      tip.innerHTML += `<br><b style="color:${item.color}">${item.label}</b> ${format(n)}`;
    }
    tip.hidden = false;
    tip.style.left = `${Math.min(width - tip.offsetWidth, Math.max(0, Number(x(point)) + 12))}px`;
  };
  element.onpointerleave = () => {
    tip.hidden = true;
    cursor.innerHTML = '';
  };
}
