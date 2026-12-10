// VirtDeck frontend — dependency-free single page app.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

/* ------------------------------------------------------------------ icons */
const P = {
  overview: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
  vm: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  net: '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M12 7.5v4M12 11.5l-6 5M12 11.5l6 5"/>',
  jobs: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 21h16"/>',
  play: '<path d="M7 4.5v15l13-7.5z"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="1.5"/>',
  power: '<path d="M12 3v9"/><path d="M6.3 7.3a8 8 0 1 0 11.4 0"/>',
  pause: '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
  reboot: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
  more: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  screen: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M7 21h10"/>',
  code: '<path d="M8 8l-5 4 5 4M16 8l5 4-5 4M14 5l-4 14"/>',
  terminal: '<rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M6.5 9l3 3-3 3M12 15h5"/>',
  cog: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 20h16"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  mem: '<rect x="3" y="7" width="18" height="10" rx="1.5"/><path d="M7 7v10M11 7v10M15 7v10M19 17v3M5 17v3"/>',
  check: '<path d="M5 12l5 5 9-10"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  back: '<path d="M15 6l-6 6 6 6"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  expand: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  kbd: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
  disc: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.9-3M4 13a8 8 0 0 0 14.9 3"/><path d="M4 4v4h4M20 20v-4h-4"/>',
  restore: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><path d="M12 8v4l3 2"/>',
  bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  port: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 15v-4h2V9h4v2h2v4z"/>',
  bridge: '<path d="M3 17h18M5 17V9M19 17V9M3 9c3 0 6-3 9-3s6 3 9 3M9 17v-6M15 17v-6"/>',
  bond: '<path d="M4 7h6a3 3 0 0 1 0 6H8M20 17h-6a3 3 0 0 1 0-6h2"/>',
  vlan: '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="1.5"/><circle cx="14" cy="12" r="1.5"/><circle cx="10" cy="18" r="1.5"/>',
  warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
  eject: '<path d="M5 15l7-9 7 9z"/><path d="M5 19h14"/>',
  down: '<path d="M6 9l6 6 6-6"/>',
  cluster: '<rect x="9" y="2.5" width="6" height="6" rx="1.2"/><rect x="2.5" y="15.5" width="6" height="6" rx="1.2"/><rect x="15.5" y="15.5" width="6" height="6" rx="1.2"/><path d="M12 8.5v3.5M12 12l-6.5 3.5M12 12l6.5 3.5"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M14 9l2 2"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 13h6M9 17h6"/>',
  usb: '<circle cx="12" cy="19" r="2"/><path d="M12 17V4"/><path d="M10 6l2-2.5L14 6"/><path d="M12 13.5l-4-2.5V8.5"/><rect x="6.5" y="6" width="3" height="2.5"/><path d="M12 11l4-2.5V7.5"/><circle cx="16" cy="6" r="1.4"/>',
};
const icon = (name, size = 16, extra = '') =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" ${extra}>${P[name] || ''}</svg>`;

/* ---------------------------------------------------------------- helpers */
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const enc = encodeURIComponent;
function bytes(n, d = 1) {
  if (n == null || isNaN(n)) return '—';
  const u = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'];
  let i = 0;
  while (Math.abs(n) >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i === 0 ? 0 : d).replace(/\.0+$/, '')} ${u[i]}`;
}
const pct = (a, b) => (b ? Math.max(0, Math.min(100, (a / b) * 100)) : 0);
const barColor = (p) => (p > 90 ? 'red' : p > 70 ? 'amber' : '');
const ago = (ts) => {
  const s = Math.floor(Date.now() / 1000 - ts);
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return new Date(ts * 1000).toLocaleString();
};

async function api(method, path, body) {
  const opts = { method, headers: { 'X-VirtDeck': '1' }, credentials: 'same-origin' };
  if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = '/login'; throw new Error('Session expired'); }
  let data = null;
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) {
    const err = new Error((data && data.error) || `${r.status} ${r.statusText}`);
    err.code = data && data.code;
    throw err;
  }
  return data;
}
const GET = (p) => api('GET', p);
const POST = (p, b = {}) => api('POST', p, b);

function toast(msg, kind = '') {
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.textContent = msg;
  $('#toasts').append(el);
  setTimeout(() => { el.style.transition = 'opacity .3s'; el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, kind === 'bad' ? 6000 : 3200);
}

async function run(fn, okMsg) {
  try { const r = await fn(); if (okMsg) toast(okMsg, 'ok'); refresh(); return r; }
  catch (e) { toast(e.message, 'bad'); throw e; }
}

/* ------------------------------------------------------------------ modal */
function modal({ title, body, submit = 'Save', danger = false, wide = false, onSubmit, cancel = 'Cancel', onMount }) {
  return new Promise((resolve) => {
    const back = document.createElement('div');
    back.className = 'modal-back';
    back.innerHTML = `<form class="modal ${wide ? 'wide' : ''}" novalidate>
      <div class="modal-head"><h2>${esc(title)}</h2><button type="button" class="btn ghost icon sm" data-x>${icon('x')}</button></div>
      <div class="modal-body"><div class="err" hidden></div>${body}</div>
      <div class="modal-foot">
        ${cancel ? `<button type="button" class="btn" data-x>${esc(cancel)}</button>` : ''}
        ${submit ? `<button type="submit" class="btn ${danger ? 'danger solid' : 'primary'}">${esc(submit)}</button>` : ''}
      </div></form>`;
    const form = $('form', back);
    const close = (v) => { back.remove(); document.removeEventListener('keydown', onKey); resolve(v); };
    const onKey = (e) => { if (e.key === 'Escape' && back === $$('.modal-back').pop()) close(null); };
    document.addEventListener('keydown', onKey);
    $$('[data-x]', back).forEach((b) => (b.onclick = () => close(null)));
    back.addEventListener('mousedown', (e) => { if (e.target === back) close(null); });
    form.onsubmit = async (e) => {
      e.preventDefault();
      const btn = $('button[type=submit]', form);
      const errEl = $('.err', form);
      errEl.hidden = true;
      const data = Object.fromEntries(new FormData(form));
      $$('input[type=checkbox]', form).forEach((c) => (data[c.name] = c.checked));
      if (!onSubmit) return close(data);
      btn.disabled = true;
      const label = btn.innerHTML;
      btn.innerHTML = `${icon('refresh', 14, 'class="spin"')} Working…`;
      try { const r = await onSubmit(data, form); close(r ?? data); }
      catch (err) { errEl.textContent = err.message; errEl.hidden = false; btn.disabled = false; btn.innerHTML = label; }
    };
    document.body.append(back);
    onMount && onMount(form);
    setTimeout(() => { const f = $('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), select, textarea', form); f && f.focus(); }, 30);
  });
}
const confirmBox = (title, text, submit = 'Confirm', danger = true, extra = '') =>
  modal({ title, body: `<p>${text}</p>${extra}`, submit, danger });

function menu(anchor, items) {
  $$('.menu').forEach((m) => m.remove());
  const m = document.createElement('div');
  m.className = 'menu';
  m.innerHTML = items.map((it, i) => (it === '-' ? '<hr>' :
    `<button data-i="${i}" class="${it.danger ? 'danger' : ''}" ${it.disabled ? 'disabled style="opacity:.4"' : ''}>${icon(it.icon || 'more', 15)}${esc(it.label)}</button>`)).join('');
  document.body.append(m);
  const r = anchor.getBoundingClientRect();
  const w = m.offsetWidth, h = m.offsetHeight;
  m.style.left = `${Math.max(8, Math.min(r.right - w, innerWidth - w - 8))}px`;
  m.style.top = `${r.bottom + h + 6 > innerHeight ? r.top - h - 6 : r.bottom + 6}px`;
  m.onclick = (e) => { const b = e.target.closest('button'); if (!b || b.disabled) return; m.remove(); items[+b.dataset.i].run(); };
  setTimeout(() => document.addEventListener('mousedown', function off(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener('mousedown', off); } }), 0);
}

/* ------------------------------------------------------------------ state */
const S = { hn: null, draft: null, draftBase: '', host: null, domains: [], pools: [], networks: [], jobs: [], filter: '', stateFilter: 'all', selPool: null };
let current = null; // { name, params }
let pollTimer = null;
let rfb = null;

/* ----------------------------------------------------------------- router */
const routes = {
  overview: { title: 'Overview', icon: 'overview', render: viewOverview },
  machines: { title: 'Machines', icon: 'vm', render: viewMachines },
  storage: { title: 'Storage', icon: 'disk', render: viewStorage },
  networks: { title: 'Virtual networks', icon: 'net', render: viewNetworks },
  usb: { title: 'USB devices', icon: 'usb', render: viewUsb },
  hostnet: { title: 'Host network', icon: 'port', render: viewHostNet },
  k8s: { title: 'Kubernetes', icon: 'cluster', render: viewK8s },
  terminal: { title: 'Terminal', icon: 'terminal', render: viewTerminal },
  jobs: { title: 'Downloads', icon: 'jobs', render: viewJobs },
};

function renderNav() {
  const name = current?.name;
  const counts = {
    machines: S.domains.length ? `${S.domains.filter((d) => d.active).length}/${S.domains.length}` : '',
    storage: S.pools.length || '',
    networks: S.networks.length || '',
    usb: S.usbCount || '',
    jobs: S.jobs.filter((j) => j.status === 'running').length || '',
    k8s: S.k8sCount || '',
    terminal: S.term?.state === 'open' ? '●' : '',
  };
  $('#nav').innerHTML = Object.entries(routes).map(([k, r]) =>
    `<a href="#/${k}" class="${name === k ? 'active' : ''}">${icon(r.icon, 17)}<span>${r.title}</span><span class="count">${counts[k] ?? ''}</span></a>`).join('');
}

function parseHash() {
  const parts = location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent).filter(Boolean);
  const name = routes[parts[0]] ? parts[0] : 'overview';
  return { name, params: parts.slice(1) };
}

const VERSION = document.querySelector('meta[name="virtdeck-version"]')?.content || '';

// Every navigation bumps navSeq. Rendering is async (it awaits the API), so work that
// started on a page the user has already left must not touch the new page's DOM or
// report errors — it just stops.
let navSeq = 0;
const stale = (seq) => seq !== navSeq;

async function navigate() {
  const seq = ++navSeq;
  if (rfb) { try { if (!rfb._vdDown) rfb.disconnect(); } catch { /* */ } rfb = null; }
  current = parseHash();
  document.title = `${routes[current.name].title} · VirtDeck v${VERSION}`;
  $('#sidebar').classList.remove('open');
  renderNav();
  $('#view').innerHTML = '<div class="skeleton" style="width:220px;height:26px;margin-bottom:24px"></div><div class="skeleton" style="height:120px"></div>';
  try {
    await routes[current.name].render(true);
  } catch (e) {
    if (stale(seq)) return;          // user moved on while this page was loading
    console.warn(e);
    toast(e.message || String(e), 'bad');
  }
}

async function refresh() {
  if (!current || document.hidden) return;
  const seq = navSeq;
  try {
    await routes[current.name].render(false);
    if (!stale(seq)) $('#conn-dot').className = 'dot running';
  } catch (e) {
    if (stale(seq)) return;          // a page change raced this refresh: not a failure
    $('#conn-dot').className = 'dot crashed';
    console.warn(e);
  }
}

async function loadHost() {
  const o = await GET('/api/overview');
  S.host = o.host;
  S.domains = o.domains;
  $('#host-name').textContent = S.host.hostname;
  $('#host-uri').textContent = S.host.uri;
  renderNav();
}

/* --------------------------------------------------------------- overview */
async function viewOverview(first) {
  const [, hostNics] = await Promise.all([loadHost(), GET('/api/host/nics').catch(() => null)]);
  const h = S.host;
  const memUsed = h.mem_total - h.mem_free;
  const memP = pct(memUsed, h.mem_total);
  const allocMem = S.domains.filter((d) => d.active).reduce((a, d) => a + d.memory, 0);
  const allocCpu = S.domains.filter((d) => d.active).reduce((a, d) => a + d.vcpus, 0);
  const running = S.domains.filter((d) => d.active);
  if (first) {
    $('#view').innerHTML = `
      <div class="page-head"><div><h1>Overview</h1><div class="sub">${esc(h.hostname)} · ${esc(h.hypervisor)} ${esc(h.hypervisor_version)} · libvirt ${esc(h.libvirt_version)}</div></div>
      <div class="spacer"></div><button class="btn primary" id="new-vm">${icon('plus')} New machine</button></div>
      <div id="live"></div>`;
    $('#new-vm').onclick = createVmWizard;
  }
  $('#live').innerHTML = `
    <div class="grid stats">
      <div class="card stat"><div class="label">${icon('cpu', 14)} Host CPU</div>
        <div class="value">${h.cpu_pct == null ? '—' : h.cpu_pct.toFixed(0)}<small>%</small></div>
        <div class="bar ${barColor(h.cpu_pct || 0)}"><i style="width:${h.cpu_pct || 0}%"></i></div>
        <div class="hint mt" style="margin-top:8px">${h.cpus} threads · ${allocCpu} vCPU allocated</div></div>
      <div class="card stat"><div class="label">${icon('mem', 14)} Memory</div>
        <div class="value">${bytes(memUsed)} <small>/ ${bytes(h.mem_total)}</small></div>
        <div class="bar ${barColor(memP)}"><i style="width:${memP}%"></i></div>
        <div class="hint" style="margin-top:8px">${bytes(allocMem)} assigned to running VMs</div></div>
      <div class="card stat"><div class="label">${icon('vm', 14)} Machines</div>
        <div class="value">${h.domains_running} <small>running / ${h.domains_total}</small></div>
        <div class="bar green"><i style="width:${pct(h.domains_running, h.domains_total)}%"></i></div>
        <div class="hint" style="margin-top:8px">${h.domains_total - h.domains_running} stopped</div></div>
      <div class="card stat"><div class="label">${icon('bolt', 14)} Acceleration</div>
        <div class="value" style="font-size:20px;margin-top:14px">${h.kvm ? '<span class="badge running" style="text-transform:none">KVM available</span>' : '<span class="badge paused" style="text-transform:none">No /dev/kvm — emulation only</span>'}</div>
        <div class="hint">${esc(h.cpu_model)} · ${h.sockets}S/${h.cores}C/${h.threads}T</div></div>
    </div>
    <div class="grid two">
      <div class="card"><div class="card-head"><h3>Running machines</h3><div class="spacer"></div><a href="#/machines" class="btn sm ghost">View all</a></div>
        ${running.length ? `<div class="table-wrap"><table class="t"><tbody>${running.map((d) => `
          <tr class="click" data-uuid="${d.uuid}">
            <td><div class="name-cell"><span class="dot ${d.state}"></span><div><div class="n">${esc(d.name)}</div><div class="s">${d.vcpus} vCPU · ${bytes(d.memory)}</div></div></div></td>
            <td class="hide-sm">${d.nics.flatMap((n) => n.ips).slice(0, 2).map((ip) => `<span class="ip">${esc(ip)}</span>`).join('') || '<span class="faint">—</span>'}</td>
            <td style="width:170px"><div class="mini-bar"><div class="bar ${barColor(d.cpu_pct || 0)}"><i style="width:${d.cpu_pct || 0}%"></i></div><span>${d.cpu_pct == null ? '…' : d.cpu_pct.toFixed(0) + '%'}</span></div></td>
          </tr>`).join('')}</tbody></table></div>`
        : `<div class="empty">${icon('vm', 34)}<h3>Nothing running</h3><div>Start a machine or create a new one.</div></div>`}
      </div>
      <div class="card"><div class="card-head"><h3>Host</h3></div><div class="card-body">
        <dl class="kv">
          <dt>Hostname</dt><dd>${esc(h.hostname)}</dd>
          <dt>Connection</dt><dd class="mono">${esc(h.uri)}</dd>
          <dt>Hypervisor</dt><dd>${esc(h.hypervisor)} ${esc(h.hypervisor_version)}</dd>
          <dt>libvirt</dt><dd>${esc(h.libvirt_version)}</dd>
          <dt>CPU</dt><dd>${esc(h.cpu_model)} · ${h.cpus} threads @ ${h.mhz} MHz</dd>
          <dt>Memory</dt><dd>${bytes(h.mem_total)} total · ${bytes(h.mem_free)} free</dd>
          ${hostNics ? `<dt>Network</dt><dd>${hostNicSummary(hostNics)}</dd>` : ''}
        </dl></div></div>
    </div>
    ${hostNics ? hostNicsCard(hostNics) : ''}`;
  $$('#live tr[data-uuid]').forEach((tr) => (tr.onclick = () => (location.hash = `#/machines/${tr.dataset.uuid}`)));
}

/* ------------------------------------------------------ host network interfaces */
const isPhys = (n) => ['ethernet', 'wireless', 'veth'].includes(n.kind);
function bitRate(bps) {
  if (bps == null) return '…';
  const b = bps * 8;
  if (b < 1e3) return `${b.toFixed(0)} bit/s`;
  if (b < 1e6) return `${(b / 1e3).toFixed(b < 1e4 ? 1 : 0)} kbit/s`;
  if (b < 1e9) return `${(b / 1e6).toFixed(b < 1e7 ? 1 : 0)} Mbit/s`;
  return `${(b / 1e9).toFixed(2)} Gbit/s`;
}
const linkSpeed = (mbps) => (!mbps ? '' : mbps >= 1000 ? `${mbps / 1000} Gb/s` : `${mbps} Mb/s`);

function hostNicSummary(list) {
  const phys = list.filter(isPhys);
  const up = phys.filter((n) => n.carrier).length;
  const drivers = [...new Set(phys.map((n) => n.driver).filter(Boolean))];
  return `${phys.length} physical NIC${phys.length === 1 ? '' : 's'} · ${up} with link${drivers.length ? ` · <span class="mono">${drivers.map(esc).join(', ')}</span>` : ''}`;
}

function hostNicsCard(list) {
  const rows = list.map((n) => {
    const cap = n.speed ? (n.speed * 1e6) / 8 : null; // bytes/s at line rate
    const bar = (rate) => (cap && rate != null ? `<div class="bar thin"><i style="width:${Math.min(100, (rate / cap) * 100).toFixed(1)}%"></i></div>` : '');
    const role = n.master ? `<span class="badge raw">in ${esc(n.master)}</span>`
      : n.libvirt_network ? `<span class="badge accent raw">libvirt: ${esc(n.libvirt_network)}</span>`
      : n.kind === 'bond' ? '<span class="badge accent raw">bond</span>' : n.kind === 'bridge' ? '<span class="badge accent raw">bridge</span>' : '';
    return `<tr>
      <td><div class="name-cell"><div class="ico-box" style="${n.carrier ? 'color:var(--green)' : ''}">${icon(KIND_ICON[n.kind] || 'port', 15)}</div>
        <div><div class="n">${esc(n.name)}</div><div class="s">${esc(n.driver || n.kind)}${n.mtu && n.mtu !== 1500 ? ` · MTU ${n.mtu}` : ''}</div></div></div></td>
      <td><span class="dot ${n.carrier ? 'running' : n.up ? 'paused' : ''}" style="display:inline-block;margin-right:7px"></span>${n.carrier ? (linkSpeed(n.speed) || 'up') : n.up ? 'no link' : 'down'}</td>
      <td class="hide-sm">${n.addresses.map((a) => `<span class="ip">${esc(a)}</span>`).join('') || '<span class="faint">—</span>'}</td>
      <td class="hide-sm">${role}</td>
      <td class="rate"><span>↓ ${bitRate(n.rx_rate)}</span>${bar(n.rx_rate)}</td>
      <td class="rate"><span>↑ ${bitRate(n.tx_rate)}</span>${bar(n.tx_rate)}</td></tr>`;
  }).join('');
  return `<div class="card mt"><div class="card-head"><h3>Network interfaces</h3><span class="faint" style="font-size:12px">live traffic · bars show share of link speed</span><div class="spacer"></div>
      <a href="#/hostnet" class="btn sm ghost">Configure ${icon('back', 12, 'style="transform:rotate(180deg)"')}</a></div>
    ${list.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Interface</th><th>Link</th><th class="hide-sm">Addresses</th><th class="hide-sm">Role</th><th>Receive</th><th>Transmit</th></tr></thead>
    <tbody>${rows}</tbody></table></div>` : '<div class="empty" style="padding:24px">No network interfaces found.</div>'}</div>`;
}

/* --------------------------------------------------------------- machines */
function vmActions(d) {
  const A = (a, msg) => () => run(() => POST(`/api/domains/${d.uuid}/action/${a}`), msg);
  const items = [];
  if (!d.active) items.push({ label: 'Start', icon: 'play', run: A('start', `Starting ${d.name}`) });
  if (d.state === 'running') {
    items.push({ label: 'Shut down', icon: 'power', run: A('shutdown', `Shutdown signal sent to ${d.name}`) });
    items.push({ label: 'Reboot', icon: 'reboot', run: A('reboot', `Reboot requested for ${d.name}`) });
    items.push({ label: 'Pause', icon: 'pause', run: A('suspend', `${d.name} paused`) });
  }
  if (d.state === 'paused') items.push({ label: 'Resume', icon: 'play', run: A('resume', `${d.name} resumed`) });
  if (d.active) {
    items.push('-');
    items.push({ label: 'Force reset', icon: 'refresh', run: async () => { if (await confirmBox('Force reset?', `Hard-reset <b>${esc(d.name)}</b> like pressing the reset button. Unsaved data in the guest will be lost.`, 'Reset')) A('reset', 'Reset')(); } });
    items.push({ label: 'Force off', icon: 'stop', danger: true, run: async () => { if (await confirmBox('Force power off?', `Pull the plug on <b>${esc(d.name)}</b>. Unsaved data in the guest will be lost.`, 'Power off')) A('destroy', `${d.name} powered off`)(); } });
  }
  items.push('-');
  items.push({ label: 'Console', icon: 'screen', disabled: !d.active, run: () => (location.hash = `#/machines/${d.uuid}/console`) });
  items.push({ label: 'Snapshots', icon: 'camera', run: () => (location.hash = `#/machines/${d.uuid}/snapshots`) });
  items.push({ label: d.autostart ? 'Disable autostart' : 'Enable autostart', icon: 'bolt', run: A(d.autostart ? 'autostart-off' : 'autostart-on', 'Autostart updated') });
  items.push({ label: 'Clone…', icon: 'copy', disabled: d.active, run: () => cloneVm(d) });
  items.push({ label: 'Delete…', icon: 'trash', danger: true, run: () => deleteVm(d) });
  return items;
}

async function viewMachines(first) {
  if (current.params[0]) return viewMachine(first);
  if (first) {
    $('#view').innerHTML = `
      <div class="page-head"><div><h1>Machines</h1><div class="sub">Virtual machines defined on this host</div></div>
        <div class="spacer"></div><button class="btn primary" id="new-vm">${icon('plus')} New machine</button></div>
      <div class="toolbar">
        <label class="search">${icon('search', 15)}<input id="flt" placeholder="Filter by name or IP…" value="${esc(S.filter)}"></label>
        <div class="seg" id="seg">${['all', 'running', 'stopped'].map((s) => `<button data-s="${s}" class="${S.stateFilter === s ? 'on' : ''}">${s[0].toUpperCase() + s.slice(1)}</button>`).join('')}</div>
      </div>
      <div class="card" id="live"></div>`;
    $('#new-vm').onclick = createVmWizard;
    $('#flt').oninput = (e) => { S.filter = e.target.value; drawMachines(); };
    $$('#seg button').forEach((b) => (b.onclick = () => { S.stateFilter = b.dataset.s; $$('#seg button').forEach((x) => x.classList.toggle('on', x === b)); drawMachines(); }));
  }
  const o = await GET('/api/overview');
  S.host = o.host; S.domains = o.domains;
  renderNav();
  drawMachines();
}

function drawMachines() {
  const f = S.filter.toLowerCase();
  const list = S.domains.filter((d) =>
    (S.stateFilter === 'all' || (S.stateFilter === 'running' ? d.active : !d.active)) &&
    (!f || d.name.toLowerCase().includes(f) || d.nics.some((n) => n.ips.some((ip) => ip.includes(f)))));
  const live = $('#live');
  if (!live) return;
  if (!S.domains.length) {
    live.innerHTML = `<div class="empty">${icon('vm', 38)}<h3>No machines yet</h3><div style="margin-bottom:16px">Create your first virtual machine from an ISO.</div><button class="btn primary" id="new-vm2">${icon('plus')} New machine</button></div>`;
    $('#new-vm2').onclick = createVmWizard;
    return;
  }
  live.innerHTML = `<div class="table-wrap"><table class="t">
    <thead><tr><th>Name</th><th>State</th><th class="hide-sm">vCPU</th><th class="hide-sm">Memory</th><th>CPU</th><th class="hide-sm">Addresses</th><th></th></tr></thead>
    <tbody>${list.map((d) => `
      <tr class="click" data-uuid="${d.uuid}">
        <td><div class="name-cell"><div class="ico-box" style="${d.active ? 'color:var(--green)' : ''}">${icon('vm', 17)}</div><div><div class="n">${esc(d.name)}</div><div class="s">${d.autostart ? 'autostart · ' : ''}${d.firmware.toUpperCase()}${d.snapshot_count ? ` · ${d.snapshot_count} snapshot${d.snapshot_count > 1 ? 's' : ''}` : ''}</div></div></div></td>
        <td><span class="badge ${d.state}"><span class="dot ${d.state}" style="box-shadow:none"></span>${d.state.replace('-', ' ')}</span>${powerBadge(d)}</td>
        <td class="num hide-sm">${d.vcpus}</td>
        <td class="num hide-sm">${bytes(d.memory)}</td>
        <td style="width:150px">${d.active ? `<div class="mini-bar"><div class="bar ${barColor(d.cpu_pct || 0)}"><i style="width:${d.cpu_pct || 0}%"></i></div><span>${d.cpu_pct == null ? '…' : d.cpu_pct.toFixed(0) + '%'}</span></div>` : '<span class="faint">—</span>'}</td>
        <td class="hide-sm">${d.nics.flatMap((n) => n.ips).slice(0, 2).map((ip) => `<span class="ip">${esc(ip)}</span>`).join('') || '<span class="faint">—</span>'}</td>
        <td class="actions">
          ${d.power?.status === 'unresponsive' ? `<button class="btn sm danger" data-act="power-force">${d.power.action === 'reboot' ? 'Force reset' : 'Force off'}</button> ` : ''}${d.active
            ? `<button class="btn sm icon" data-act="console" title="Console">${icon('screen', 15)}</button> <button class="btn sm icon" data-act="shutdown" title="Shut down">${icon('power', 15)}</button>`
            : `<button class="btn sm icon" data-act="start" title="Start" style="color:var(--green)">${icon('play', 14)}</button>`}
          <button class="btn sm icon ghost" data-act="more" title="More">${icon('more', 16)}</button>
        </td>
      </tr>`).join('') || `<tr><td colspan="7"><div class="empty" style="padding:30px">No machines match this filter.</div></td></tr>`}
    </tbody></table></div>`;
  $$('tr[data-uuid]', live).forEach((tr) => {
    const d = S.domains.find((x) => x.uuid === tr.dataset.uuid);
    tr.onclick = (e) => {
      const b = e.target.closest('[data-act]');
      if (!b) return (location.hash = `#/machines/${d.uuid}`);
      e.stopPropagation();
      const a = b.dataset.act;
      if (a === 'more') return menu(b, vmActions(d));
      if (a === 'console') return (location.hash = `#/machines/${d.uuid}/console`);
      run(() => POST(`/api/domains/${d.uuid}/action/${a}`), a === 'start' ? `Starting ${d.name}` : a === 'power-force' ? `Forced ${d.name}` : `Shutdown requested for ${d.name}`);
    };
  });
}

async function deleteVm(d) {
  const r = await modal({
    title: `Delete ${d.name}?`, danger: true, submit: 'Delete machine',
    body: `<p>This removes the machine definition${d.active ? ' and powers it off immediately' : ''}. Snapshots metadata will be removed.</p>
      <label class="check"><input type="checkbox" name="storage"> Also delete its disk images (${d.disks.filter((x) => x.device === 'disk').length})</label>
      <div class="field"><label>Type <b>${esc(d.name)}</b> to confirm</label><input class="input" name="confirm" autocomplete="off"></div>`,
    onSubmit: async (v) => {
      if (v.confirm !== d.name) throw new Error('Name does not match');
      await api('DELETE', `/api/domains/${d.uuid}?storage=${v.storage ? 1 : 0}`);
    },
  });
  if (r) { toast(`${d.name} deleted`, 'ok'); if (current.params[0]) location.hash = '#/machines'; else refresh(); }
}

async function cloneVm(d) {
  const r = await modal({
    title: `Clone ${d.name}`, submit: 'Clone',
    body: `<p>Creates a full copy, including disk images. MAC addresses are regenerated.</p>
      <div class="field"><label>New name</label><input class="input" name="name" value="${esc(d.name)}-clone" required></div>`,
    onSubmit: (v) => POST(`/api/domains/${d.uuid}/clone`, { name: v.name.trim() }),
  });
  if (r) { toast('Clone created', 'ok'); location.hash = `#/machines/${r.uuid}`; }
}

/* ------------------------------------------------------------ VM detail */
async function viewMachine(first) {
  const [id, tab = 'overview'] = current.params;
  const d = await GET(`/api/domains/${enc(id)}`);
  const sameVm = $('#vm-root')?.dataset.uuid === d.uuid && $('#vm-root')?.dataset.state === d.state;
  if (first || !sameVm) {
    const tabs = [['overview', 'Overview'], ['console', 'Console'], ['snapshots', `Snapshots${d.snapshot_count ? ` (${d.snapshot_count})` : ''}`], ['settings', 'Settings'], ['xml', 'XML']];
    $('#view').innerHTML = `
      <div id="vm-root" data-uuid="${d.uuid}" data-state="${d.state}">
      <div class="crumb"><a href="#/machines">${icon('back', 14)} Machines</a></div>
      <div class="vm-head">
        <div class="vm-avatar ${d.state}">${icon('vm', 24)}</div>
        <div><h1>${esc(d.name)}</h1><div class="meta"><span class="badge ${d.state}">${d.state.replace('-', ' ')}</span>${d.autostart ? '<span class="badge accent">autostart</span>' : ''}<span>${d.vcpus} vCPU · ${bytes(d.memory)} · ${d.firmware.toUpperCase()}</span></div></div>
        <div class="spacer" style="flex:1"></div>
        <div class="btn-group" id="vm-btns"></div>
      </div>
      <div id="vm-power"></div>
      <div class="tabs">${tabs.map(([k, l]) => `<a href="#/machines/${d.uuid}/${k}" class="${tab === k ? 'on' : ''}">${l}</a>`).join('')}</div>
      <div id="tab"></div></div>`;
    const btns = $('#vm-btns');
    if (!d.active) btns.innerHTML = `<button class="btn primary" data-a="start">${icon('play', 14)} Start</button>`;
    else if (d.state === 'paused') btns.innerHTML = `<button class="btn primary" data-a="resume">${icon('play', 14)} Resume</button>`;
    else btns.innerHTML = `<button class="btn" data-a="shutdown">${icon('power', 15)} Shut down</button><button class="btn" data-a="reboot">${icon('reboot', 15)} Reboot</button>`;
    btns.insertAdjacentHTML('beforeend', `<button class="btn icon" data-a="more">${icon('more')}</button>`);
    btns.onclick = (e) => {
      const b = e.target.closest('[data-a]'); if (!b) return;
      if (b.dataset.a === 'more') return menu(b, vmActions(d));
      run(() => POST(`/api/domains/${d.uuid}/action/${b.dataset.a}`), `${b.textContent.trim()}: ${d.name}`);
    };
    drawPowerBanner(d);
    await renderTab(d, tab, true);
  } else {
    drawPowerBanner(d);
    if (tab === 'overview' || tab === 'snapshots') await renderTab(d, tab, false);
  }
}

/* -------------------------------------------------------- power requests */
function powerBadge(d) {
  const p = d.power;
  if (!p) return '';
  const what = p.action === 'reboot' ? 'reboot' : 'shutdown';
  if (p.status === 'requested') return ` <span class="badge paused" title="Waiting for the guest">${what} requested…</span>`;
  if (p.status === 'unresponsive') return ` <span class="badge crashed" title="The guest ignored the ${what} request">not responding</span>`;
  if (p.status === 'forced') return ` <span class="badge accent">${p.action === 'reboot' ? 'force-reset' : 'forced off'}</span>`;
  if (p.status === 'done' && p.action === 'reboot') return ' <span class="badge running">rebooted</span>';
  return '';
}

function drawPowerBanner(d) {
  const el = $('#vm-power');
  if (!el) return;
  const p = d.power;
  if (!p) { el.innerHTML = ''; return; }
  const reboot = p.action === 'reboot';
  const verb = reboot ? 'reboot' : 'shutdown';
  const forceLbl = reboot ? 'Force reset' : 'Force off';
  const via = p.method ? ` via ${esc(p.method)}` : '';
  let cls = 'info', ic = reboot ? 'reboot' : 'power', msg = '', btns = '';
  if (p.status === 'requested') {
    msg = `<b>${reboot ? 'Reboot' : 'Shutdown'} requested${via}</b> — waiting for the guest (${p.elapsed}s).
      ${reboot && !p.acknowledged && !p.cad_sent && p.method ? '<span class="muted">If ACPI is ignored, Ctrl+Alt+Del is tried next.</span>' : ''}
      ${p.fallback === 'force' && !p.acknowledged ? `<span class="muted">Forcing in ${p.remaining}s if it doesn't respond.</span>` : ''}
      ${p.acknowledged ? '<span class="muted">The guest agent accepted the request.</span>' : ''}`;
    btns = `<button class="btn sm danger" data-pw="power-force">${forceLbl} now</button>`;
  } else if (p.status === 'unresponsive') {
    cls = 'warn'; ic = 'warn';
    msg = `<b>The guest didn't respond to the ${verb} request</b> (tried ${esc(p.method || 'ACPI')} for ${p.elapsed}s).
      <div class="muted" style="font-size:12.5px">It probably doesn't handle ACPI power events — common for installers, live ISOs and minimal installs. Install <code>acpid</code> or <code>qemu-guest-agent</code> in the guest, or let VirtDeck force it automatically (Settings → Power).</div>`;
    btns = `<button class="btn sm" data-pw="power-dismiss">Keep waiting</button><button class="btn sm danger solid" data-pw="power-force">${forceLbl}</button>`;
  } else if (p.status === 'done') {
    cls = 'ok'; ic = 'check'; msg = reboot ? `<b>Rebooted</b>${via}.` : `<b>Shut down</b>${via}.`;
  } else if (p.status === 'forced') {
    cls = 'ok'; ic = 'check'; msg = `<b>${reboot ? 'Reset' : 'Powered off'} forcefully</b> after the guest didn't respond to the ${verb} request.`;
  } else if (p.status === 'stopped') {
    cls = 'warn'; ic = 'warn'; msg = '<b>The machine powered off</b> instead of rebooting.';
  } else if (p.status === 'unknown') {
    cls = 'warn'; ic = 'warn'; msg = `<b>Reboot requested${via}</b>, but VirtDeck can't observe reboots on this connection. Check the console.`;
    btns = `<button class="btn sm" data-pw="power-dismiss">Dismiss</button>`;
  } else if (p.status === 'error') {
    cls = 'warn'; ic = 'warn'; msg = `<b>${reboot ? 'Reboot' : 'Shutdown'} failed:</b> ${esc(p.error || 'unknown error')}`;
    btns = `<button class="btn sm" data-pw="power-dismiss">Dismiss</button><button class="btn sm danger" data-pw="power-force">${forceLbl}</button>`;
  }
  el.innerHTML = `<div class="banner ${cls}">${icon(ic, 18)}<div style="flex:1">${msg}</div>${btns}</div>`;
  $$('[data-pw]', el).forEach((b) => (b.onclick = () => run(() => POST(`/api/domains/${d.uuid}/action/${b.dataset.pw}`),
    b.dataset.pw === 'power-force' ? `${forceLbl}: ${d.name}` : null)));
}

async function pollPower() {
  const id = current?.params?.[0];
  if (!id) return;
  const seq = navSeq;
  try {
    const d = await GET(`/api/domains/${enc(id)}`);
    if (stale(seq)) return;
    if ($('#vm-root')?.dataset.state !== d.state) return navigate();
    drawPowerBanner(d);
  } catch { /* transient */ }
}

async function renderTab(d, tab, first) {
  const el = $('#tab');
  if (tab === 'overview') {
    el.innerHTML = `<div class="grid two">
      <div class="card"><div class="card-head"><h3>Details</h3></div><div class="card-body"><dl class="kv">
        <dt>State</dt><dd><span class="badge ${d.state}">${d.state}</span></dd>
        <dt>UUID</dt><dd class="mono">${d.uuid}</dd>
        <dt>vCPUs</dt><dd>${d.vcpus}</dd>
        <dt>Memory</dt><dd>${bytes(d.memory)}${d.active && d.memory_used ? ` <span class="faint">(${bytes(d.memory_used)} current)</span>` : ''}</dd>
        <dt>CPU usage</dt><dd>${d.active ? `<div class="mini-bar" style="max-width:260px"><div class="bar ${barColor(d.cpu_pct || 0)}"><i style="width:${d.cpu_pct || 0}%"></i></div><span>${d.cpu_pct == null ? '…' : d.cpu_pct.toFixed(1) + '%'}</span></div>` : '—'}</dd>
        <dt>Firmware</dt><dd>${d.firmware.toUpperCase()}</dd>
        <dt>Machine</dt><dd>${esc(d.arch || '')} ${esc(d.machine || '')}</dd>
        <dt>Display</dt><dd>${d.graphics ? `${esc(d.graphics.type).toUpperCase()} ${d.graphics.port && d.graphics.port !== '-1' ? `· ${esc(d.graphics.listen || '')}:${esc(d.graphics.port)}` : ''}` : 'none'}</dd>
        <dt>Persistent</dt><dd>${d.persistent ? 'yes' : 'no (transient)'}</dd>
        ${d.settings?.auto_eject ? `<dt>Install media</dt><dd><span class="badge accent" title="Set under Settings → Install media">${icon('eject', 12)} ejects at next reboot</span></dd>` : ''}
        ${d.description ? `<dt>Description</dt><dd>${esc(d.description)}</dd>` : ''}
      </dl></div></div>
      <div>
        <div class="card"><div class="card-head"><h3>Storage</h3><div class="spacer"></div>
          ${d.disks.filter((x) => x.device === 'cdrom' && x.source).length > 1 ? `<button class="btn sm" id="eject-all">${icon('eject', 13)} Eject all</button>` : ''}</div>
          <div class="card-body" style="padding-top:4px;padding-bottom:4px"><div class="list">
          ${d.disks.map((x) => driveRow(d, x)).join('') || '<div class="list-item faint">No disks</div>'}
        </div></div></div>
        ${nicCardHtml(d)}
        ${usbCardHtml(d)}
      </div></div>`;
    $$('[data-cd]', el).forEach((b) => (b.onclick = () => changeMedia(d, b.dataset.cd)));
    bindNicCard(d, el);
    $$('[data-eject]', el).forEach((b) => (b.onclick = () => ejectDrive(d, b.dataset.eject)));
    $$('[data-eject-more]', el).forEach((b) => (b.onclick = () => ejectMenu(d, b.dataset.ejectMore, b)));
    if ($('#eject-all', el)) $('#eject-all', el).onclick = () => ejectAll(d);
    $$('[data-usb-rm]', el).forEach((b) => (b.onclick = () => usbDetach(d, d.usb[+b.dataset.usbRm])));
    if ($('[data-usb-add]', el)) $('[data-usb-add]', el).onclick = () => usbShare({ vm: d });
  } else if (tab === 'console') {
    if (first) await renderConsole(d, el);
  } else if (tab === 'snapshots') {
    const snaps = await GET(`/api/domains/${d.uuid}/snapshots`);
    el.innerHTML = `<div class="card"><div class="card-head"><h3>Snapshots</h3><div class="spacer"></div><button class="btn primary sm" id="snap-new">${icon('camera', 14)} Take snapshot</button></div>
      ${snaps.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Name</th><th>Taken</th><th>VM state</th><th class="hide-sm">Description</th><th></th></tr></thead><tbody>
      ${snaps.map((s) => `<tr><td><div class="name-cell"><div class="ico-box">${icon('camera', 15)}</div><div><div class="n">${esc(s.name)} ${s.current ? '<span class="badge accent">current</span>' : ''}</div>${s.parent ? `<div class="s">from ${esc(s.parent)}</div>` : ''}</div></div></td>
        <td>${ago(s.created)}</td><td><span class="badge ${s.state}">${esc(s.state)}</span></td><td class="hide-sm muted">${esc(s.description)}</td>
        <td class="actions"><button class="btn sm" data-rev="${esc(s.name)}">${icon('restore', 14)} Revert</button> <button class="btn sm icon danger" data-del="${esc(s.name)}">${icon('trash', 14)}</button></td></tr>`).join('')}
      </tbody></table></div>` : `<div class="empty">${icon('camera', 34)}<h3>No snapshots</h3><div>Snapshots capture disk${d.active ? ' and memory' : ''} state so you can roll back later.</div></div>`}</div>
      <p class="faint" style="font-size:12px;margin-top:10px">Internal snapshots require qcow2 disks. UEFI guests may need libvirt ≥ 9.x for snapshots.</p>`;
    $('#snap-new').onclick = async () => {
      const r = await modal({
        title: 'Take snapshot', submit: 'Create snapshot',
        body: `<div class="field"><label>Name</label><input class="input" name="name" value="snap-${new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '')}" required></div>
          <div class="field"><label>Description</label><input class="input" name="description" placeholder="Optional"></div>`,
        onSubmit: (v) => POST(`/api/domains/${d.uuid}/snapshots`, v),
      });
      if (r) { toast('Snapshot created', 'ok'); renderTab(d, 'snapshots'); }
    };
    $$('[data-rev]', el).forEach((b) => (b.onclick = async () => {
      if (await confirmBox('Revert to snapshot?', `Revert <b>${esc(d.name)}</b> to <b>${esc(b.dataset.rev)}</b>. Changes since then will be lost.`, 'Revert'))
        run(() => POST(`/api/domains/${d.uuid}/snapshots/${enc(b.dataset.rev)}/revert`), 'Reverted');
    }));
    $$('[data-del]', el).forEach((b) => (b.onclick = async () => {
      if (await confirmBox('Delete snapshot?', `Delete snapshot <b>${esc(b.dataset.del)}</b>?`, 'Delete'))
        run(() => api('DELETE', `/api/domains/${d.uuid}/snapshots/${enc(b.dataset.del)}`), 'Snapshot deleted');
    }));
  } else if (tab === 'settings') {
    const memMiB = Math.round(d.memory / 1048576);
    const maxMem = Math.max(Math.floor((S.host?.mem_total || 8 * 2 ** 30) / 1048576), memMiB);
    const maxCpu = Math.max(S.host?.cpus || 8, d.vcpus);
    el.innerHTML = `<div class="grid two">
      <form class="card" id="res-form"><div class="card-head"><h3>Resources</h3></div><div class="card-body">
        <div class="field"><label>vCPUs</label><div class="slider-row"><input type="range" name="vcpus" min="1" max="${maxCpu}" value="${d.vcpus}"><output>${d.vcpus}</output></div></div>
        <div class="field"><label>Memory</label><div class="slider-row"><input type="range" name="memory" min="256" max="${maxMem}" step="256" value="${memMiB}"><output>${bytes(memMiB * 1048576)}</output></div></div>
        <p class="faint" style="font-size:12px">${d.active ? 'Changes are saved to the configuration and apply on next boot.' : 'Changes apply on next start.'}</p>
        <button class="btn primary" type="submit">Save resources</button>
      </div></form>
      <div class="card"><div class="card-head"><h3>Management</h3></div><div class="card-body"><div class="list">
        <div class="list-item"><div class="grow"><div class="t1">Start on boot</div><div class="faint" style="font-size:12.5px">Start this machine when libvirtd starts</div></div>
          <button class="btn sm" id="as-btn">${d.autostart ? 'Disable' : 'Enable'}</button></div>
        <div class="list-item"><div class="grow"><div class="t1">Clone</div><div class="faint" style="font-size:12.5px">Full copy including disks (machine must be off)</div></div>
          <button class="btn sm" id="clone-btn" ${d.active ? 'disabled' : ''}>Clone…</button></div>
        <div class="list-item"><div class="grow"><div class="t1" style="color:var(--red)">Delete machine</div><div class="faint" style="font-size:12.5px">Remove definition and optionally its disks</div></div>
          <button class="btn sm danger" id="del-btn">Delete…</button></div>
      </div></div></div></div>
      <form class="card mt" id="pw-form"><div class="card-head"><h3>Power</h3><span class="faint" style="font-size:12px">what Reboot and Shut down do when the guest ignores them</span></div><div class="card-body">
        <div class="row3">
          <div class="field"><label>If the guest doesn't respond</label><select class="input" name="power_fallback">
            <option value="ask" ${d.settings.power_fallback === 'ask' ? 'selected' : ''}>Tell me (offer Force)</option>
            <option value="force" ${d.settings.power_fallback === 'force' ? 'selected' : ''}>Force reset / power off automatically</option></select></div>
          <div class="field"><label>Give up after (seconds)</label><input class="input" type="number" name="power_timeout" min="15" max="3600" value="${d.settings.power_timeout}"></div>
          <div class="field"><label>Guest OS</label><select class="input" name="os">${['linux', 'windows', 'other'].map((o) => `<option ${d.settings.os === o ? 'selected' : ''}>${o}</option>`).join('')}</select></div>
        </div>
        <label class="check"><input type="checkbox" name="cad" ${d.settings.cad ? 'checked' : ''}> Send Ctrl+Alt+Del when a reboot is ignored <span class="faint">— makes busybox/runit/systemd guests reboot cleanly even without acpid (never sent to Windows)</span></label>
        <p class="faint" style="font-size:12px">Order tried: QEMU guest agent → ACPI power button → Ctrl+Alt+Del → your choice above. Forcing is like pressing the reset/power button: unsaved data in the guest is lost.</p>
        <button class="btn primary" type="submit">Save power settings</button>
      </div></form>
      <form class="card mt" id="media-form"><div class="card-head"><h3>Install media</h3><span class="faint" style="font-size:12px">stop the installer booting again after it finishes</span></div><div class="card-body">
        <label class="check"><input type="checkbox" name="auto_eject" ${d.settings.auto_eject ? 'checked' : ''}><span>Eject the disc automatically when the machine next reboots or shuts down
          <span class="faint">— one-shot: every CD is ejected (even if the guest locked it) and this switches itself off. Leave it off if your installer needs the disc after its first restart; some do.</span></span></label>
        <div class="btn-group"><button class="btn primary" type="submit">Save</button>
          <button class="btn" type="button" id="eject-all2" ${d.disks.some((x) => x.device === 'cdrom' && x.source) ? '' : 'disabled'}>${icon('eject', 13)} Eject all discs now</button></div>
      </div></form>`;
    const f = $('#res-form');
    $$('input[type=range]', f).forEach((r) => (r.oninput = () => (r.nextElementSibling.textContent = r.name === 'memory' ? bytes(r.value * 1048576) : r.value)));
    f.onsubmit = (e) => { e.preventDefault(); run(() => POST(`/api/domains/${d.uuid}/resources`, { vcpus: +f.vcpus.value, memory: +f.memory.value }), 'Resources saved'); };
    $('#as-btn').onclick = () => run(() => POST(`/api/domains/${d.uuid}/action/${d.autostart ? 'autostart-off' : 'autostart-on'}`), 'Autostart updated').then(() => navigate());
    $('#clone-btn').onclick = () => cloneVm(d);
    $('#del-btn').onclick = () => deleteVm(d);
    const mf = $('#media-form');
    mf.onsubmit = (e) => { e.preventDefault(); run(() => api('PUT', `/api/domains/${d.uuid}/settings`, { auto_eject: mf.auto_eject.checked }), 'Install media settings saved'); };
    $('#eject-all2').onclick = () => ejectAll(d);
    const pf = $('#pw-form');
    pf.onsubmit = (e) => { e.preventDefault(); run(() => api('PUT', `/api/domains/${d.uuid}/settings`, { power_fallback: pf.power_fallback.value, power_timeout: +pf.power_timeout.value, os: pf.os.value, cad: pf.cad.checked }), 'Power settings saved'); };
  } else if (tab === 'xml') {
    const { xml } = await GET(`/api/domains/${d.uuid}/xml`);
    el.innerHTML = `<div class="toolbar"><span class="muted" style="font-size:13px">Edit the persistent domain definition. Changes apply on next boot.</span><div class="spacer" style="flex:1"></div>
      <button class="btn" id="xml-reset">Revert</button><button class="btn primary" id="xml-save">Save XML</button></div>
      <textarea class="xml-editor" id="xml" spellcheck="false"></textarea>`;
    const ta = $('#xml');
    ta.value = xml;
    ta.onkeydown = (e) => { if (e.key === 'Tab') { e.preventDefault(); const s = ta.selectionStart; ta.setRangeText('  ', s, ta.selectionEnd, 'end'); } };
    $('#xml-reset').onclick = () => (ta.value = xml);
    $('#xml-save').onclick = () => run(() => api('PUT', `/api/domains/${d.uuid}/xml`, { xml: ta.value }), 'Definition saved');
  }
}

const baseName = (p) => String(p || '').split('/').pop();

function driveRow(d, x) {
  const isCd = x.device === 'cdrom';
  // A live-only eject/insert leaves the saved config on the old disc; say so.
  const pending = isCd && x.config_source !== undefined && (x.config_source || null) !== (x.source || null);
  return `<div class="list-item"><div class="ico-box">${icon(isCd ? 'disc' : 'disk', 16)}</div>
    <div class="grow"><div class="t1">${esc(x.target)} <span class="faint" style="font-weight:400">· ${esc(x.device)} · ${esc(x.bus)}${x.format ? ' · ' + esc(x.format) : ''}</span></div>
      <div class="t2" title="${esc(x.source)}">${esc(x.source || (isCd ? 'empty' : '—'))}</div>
      ${pending ? `<div class="hint-line">${icon('restore', 12)} after a restart: ${x.config_source ? esc(baseName(x.config_source)) : 'empty'}</div>` : ''}</div>
    ${isCd ? `<div class="btn-group" style="flex-wrap:nowrap">
      ${x.source ? `<button class="btn sm" data-eject="${esc(x.target)}" title="Eject the disc">${icon('eject', 13)} Eject</button>` : ''}
      ${x.source && d.active ? `<button class="btn sm icon" data-eject-more="${esc(x.target)}" title="More eject options">${icon('down', 13)}</button>` : ''}
      <button class="btn sm" data-cd="${esc(x.target)}">${x.source ? 'Change' : 'Insert…'}</button></div>` : ''}</div>`;
}

/* One-click eject. If the guest has locked the drive, offer to force it. */
async function ejectDrive(d, target, opts = {}) {
  try {
    const r = await POST(`/api/domains/${d.uuid}/media`, { target, path: '', scope: opts.scope || 'auto', force: !!opts.force });
    toast(r.live && !r.config ? `Ejected ${target} (back after a restart)` : r.config && !r.live && d.active ? `${target} will be empty after a restart` : `Ejected ${target}`, 'ok');
    refresh();
    return r;
  } catch (e) {
    if (e.code === 'tray_locked' && !opts.force) {
      if (await confirmBox('The guest is using this drive', `<b>${esc(d.name)}</b> has locked drive <b>${esc(target)}</b> (the installer or OS is reading from it). Force the disc out anyway? It's like pulling it out of a drive whose eject button is locked — the guest may log an error.`, 'Force eject'))
        return ejectDrive(d, target, { ...opts, force: true });
      return null;
    }
    toast(e.message, 'bad');
    return null;
  }
}

function ejectMenu(d, target, anchor) {
  const E = (opts, label) => ({ label, icon: 'eject', run: () => ejectDrive(d, target, opts) });
  const items = [];
  if (d.persistent) {
    items.push(E({ scope: 'live' }, 'Eject now only — back after a restart'));
    items.push(E({ scope: 'config' }, 'Eject after the next restart only'));
  }
  items.push(E({ force: true }, 'Force eject — guest has locked the drive'));
  menu(anchor, items);
}

async function ejectAll(d, force = false) {
  let r;
  try { r = await POST(`/api/domains/${d.uuid}/media/eject-all`, { scope: 'auto', force }); }
  catch (e) { toast(e.message, 'bad'); return; }
  const locked = r.results.filter((x) => !x.ok && x.code === 'tray_locked');
  const other = r.results.filter((x) => !x.ok && x.code !== 'tray_locked');
  if (r.ejected) toast(`Ejected ${r.ejected} disc${r.ejected === 1 ? '' : 's'}`, 'ok');
  else if (!r.results.length) toast('No discs to eject', '');
  other.forEach((x) => toast(`${x.target}: ${x.error}`, 'bad'));
  refresh();
  if (locked.length && !force &&
      await confirmBox('Drives in use', `The guest has locked ${locked.map((x) => `<b>${esc(x.target)}</b>`).join(', ')}. Force ${locked.length === 1 ? 'it' : 'them'} out anyway?`, 'Force eject'))
    return ejectAll(d, true);
}

async function changeMedia(d, target) {
  const lib = await loadIsoLib();
  const cur = d.disks.find((x) => x.target === target)?.source || '';
  const scoped = d.active && d.persistent;
  const r = await modal({
    title: `Change media · ${target}`, submit: 'Apply', wide: true,
    body: `${isoPickerHtml(lib, { selected: cur, noneLabel: '— Eject (empty drive) —' })}
      ${scoped ? `<div class="field"><label>Apply</label><select class="input" name="scope">
        <option value="auto">Now and after restarts</option>
        <option value="live">Now only — back to the saved disc after a restart</option>
        <option value="config">After the next restart only</option></select></div>` : ''}
      ${d.active ? `<label class="check"><input type="checkbox" name="force"> Force it, even if the guest has locked the drive</label>` : ''}
      <p class="faint" style="font-size:12px;margin-top:8px">${d.active ? 'The disc is swapped live. Reboot the guest to boot from it.' : 'Takes effect on next start.'}</p>`,
    onMount: (f) => mountIsoPicker(f),
    onSubmit: (v) => POST(`/api/domains/${d.uuid}/media`, { target, path: isoValue(v), scope: v.scope || 'auto', force: !!v.force }),
  });
  if (r) { toast('Media updated', 'ok'); refresh(); }
}

async function renderConsole(d, el) {
  if (!d.active) {
    el.innerHTML = `<div class="card console-off"><div>${icon('screen', 36)}<h3 style="margin:10px 0 6px;color:var(--text)">Machine is ${esc(d.state)}</h3><p>Start it to open the console.</p>
      <button class="btn primary" id="c-start">${icon('play', 14)} Start</button></div></div>`;
    $('#c-start').onclick = () => run(() => POST(`/api/domains/${d.uuid}/action/start`), 'Starting').then(() => setTimeout(navigate, 800));
    return;
  }
  el.innerHTML = `<div class="console-wrap" id="cw">
    <div class="console-bar">
      <span class="status"><span class="dot" id="c-dot"></span><span id="c-status">Connecting…</span></span>
      <div style="flex:1"></div>
      <button class="btn sm" id="c-cad">${icon('kbd', 14)} Ctrl+Alt+Del</button>
      <button class="btn sm" id="c-paste" title="Type clipboard text into guest">Type text…</button>
      <div class="seg"><button class="on" data-sc="1">Scale</button><button data-sc="0">1:1</button></div>
      <button class="btn sm icon" id="c-fs" title="Fullscreen">${icon('expand', 14)}</button>
      <button class="btn sm" id="c-re">${icon('refresh', 14)} Reconnect</button>
    </div>
    <div class="console-screen"><div id="screen"></div></div></div>`;
  let RFB;
  try { RFB = (await import('/static/vendor/novnc/core/rfb.js')).default; }
  catch (e) { $('#c-status').textContent = `Failed to load noVNC: ${e.message}`; return; }
  const connect = () => {
    if (rfb) { try { if (!rfb._vdDown) rfb.disconnect(); } catch { /* */ } }
    $('#screen').innerHTML = '';
    const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/console/${d.uuid}`;
    rfb = new RFB($('#screen'), url);
    rfb.scaleViewport = $('#cw [data-sc="1"]').classList.contains('on');
    rfb.resizeSession = false;
    rfb.background = '#000';
    // The page may have moved on (tab switch) by the time noVNC fires these: guard the lookups.
    const status = (text, dot) => { const t = $('#c-status'), d = $('#c-dot'); if (t) t.textContent = text; if (d && dot) d.className = `dot ${dot}`; };
    rfb.addEventListener('connect', () => { status('Connected', 'running'); rfb.focus(); });
    const me = rfb;
    rfb.addEventListener('disconnect', (e) => { me._vdDown = true; status(e.detail.clean ? 'Disconnected' : 'Connection lost', 'crashed'); });
    rfb.addEventListener('desktopname', (e) => { status(`Connected · ${e.detail.name}`); });
    rfb.addEventListener('credentialsrequired', () => { const p = prompt('VNC password'); if (p !== null) rfb.sendCredentials({ password: p }); });
  };
  connect();
  $('#c-cad').onclick = () => rfb && rfb.sendCtrlAltDel();
  $('#c-re').onclick = connect;
  $('#c-fs').onclick = () => (document.fullscreenElement ? document.exitFullscreen() : $('#cw').requestFullscreen());
  $$('#cw [data-sc]').forEach((b) => (b.onclick = () => { $$('#cw [data-sc]').forEach((x) => x.classList.toggle('on', x === b)); if (rfb) rfb.scaleViewport = b.dataset.sc === '1'; }));
  $('#c-paste').onclick = async () => {
    const r = await modal({ title: 'Type text into guest', submit: 'Type', body: '<div class="field"><textarea class="input" name="text" rows="5" placeholder="Text is sent as keystrokes (US layout)"></textarea></div>' });
    if (r && r.text && rfb) {
      for (const ch of r.text) {
        const cp = ch === '\n' ? 0xff0d : ch.codePointAt(0);
        const ks = cp < 256 || cp === 0xff0d ? cp : 0x01000000 + cp;
        rfb.sendKey(ks); await new Promise((res) => setTimeout(res, 8));
      }
      rfb.focus();
    }
  };
}

/* -------------------------------------------------------------- ISO picker */
async function loadIsoLib() { S.isoLib = await GET('/api/isolib'); return S.isoLib; }

function isoPickerHtml(lib, { selected = '', noneLabel = 'No ISO (boot from disk / PXE)' } = {}) {
  const folders = lib.folders.filter((f) => f.count || f.pool.startsWith('iso'));
  const inLib = lib.isos.find((i) => i.path === selected);
  const loc = selected && !inLib ? '__path__' : '*';
  const warn = lib.folders.filter((f) => f.error || f.scan_error);
  return `<div class="iso-picker" data-selected="${esc(selected)}">
    <div class="row2">
      <div class="field"><label>ISO location</label><select class="input" name="iso_loc">
        <option value="*">All locations (${lib.isos.length} ISO${lib.isos.length === 1 ? '' : 's'})</option>
        ${folders.map((f) => `<option value="${esc(f.pool)}">${esc(f.path)} (${f.count})</option>`).join('')}
        <option value="__path__" ${loc === '__path__' ? 'selected' : ''}>Enter a path on the host…</option></select></div>
      <div class="field" data-iso-img><label>Image</label><select class="input" name="iso"></select></div>
      <div class="field" data-iso-path hidden><label>Path to the ISO</label><input class="input mono" name="iso_path" list="iso-dl" value="${loc === '__path__' ? esc(selected) : ''}" placeholder="/srv/isos/debian-12.iso">
        <datalist id="iso-dl">${lib.isos.map((i) => `<option value="${esc(i.path)}">`).join('')}</datalist></div>
    </div>
    <div class="iso-links"><a href="#" data-iso-add>${icon('plus', 13)} Add ISO folder…</a><a href="#" data-iso-rescan>${icon('refresh', 13)} Rescan</a>
      <span class="faint">${lib.isos.length ? '' : 'No ISOs yet — add a folder that holds them, or upload on the Storage page.'}</span></div>
    ${warn.map((f) => `<div class="iso-warn">${icon('warn', 13)} ${esc(f.path)}: ${esc(f.error || f.scan_error)}</div>`).join('')}
    <input type="hidden" name="__none" value="${esc(noneLabel)}">
  </div>`;
}

function mountIsoPicker(form) {
  const root = $('.iso-picker', form);
  if (!root) return;
  const lib = S.isoLib;
  const noneLabel = form.__none.value;
  const fill = () => {
    const loc = form.iso_loc.value;
    const isPath = loc === '__path__';
    $('[data-iso-img]', root).hidden = isPath;
    $('[data-iso-path]', root).hidden = !isPath;
    if (isPath) return;
    const keep = form.iso.value || root.dataset.selected;
    const list = lib.isos.filter((i) => loc === '*' || i.pool === loc);
    const opt = (i) => `<option value="${esc(i.path)}" ${i.path === keep ? 'selected' : ''}>${esc(i.name)} · ${bytes(i.size)}</option>`;
    let html = `<option value="">${esc(noneLabel)}</option>`;
    if (loc === '*') {
      const groups = {};
      list.forEach((i) => (groups[i.folder] ||= []).push(i));
      html += Object.entries(groups).map(([folder, items]) => `<optgroup label="${esc(folder)}">${items.map(opt).join('')}</optgroup>`).join('');
    } else html += list.map(opt).join('');
    form.iso.innerHTML = html;
  };
  form.iso_loc.onchange = fill;
  fill();
  const rerender = async (selectPool) => {
    const sel = form.iso_loc.value === '__path__' ? form.iso_path.value : form.iso.value;
    await loadIsoLib();
    root.outerHTML = isoPickerHtml(S.isoLib, { selected: sel, noneLabel });
    mountIsoPicker(form);
    if (selectPool) { form.iso_loc.value = selectPool; form.iso_loc.onchange(); }
  };
  $('[data-iso-rescan]', root).onclick = async (e) => { e.preventDefault(); await rerender(); toast(`Found ${S.isoLib.isos.length} ISO${S.isoLib.isos.length === 1 ? '' : 's'}`, 'ok'); };
  $('[data-iso-add]', root).onclick = async (e) => {
    e.preventDefault();
    const r = await addIsoFolder();
    if (r) await rerender(r.pool);
  };
}

function isoValue(v) {
  return v.iso_loc === '__path__' ? (v.iso_path || '').trim() : (v.iso || '');
}

async function addIsoFolder() {
  const r = await modal({
    title: 'Add ISO folder', submit: 'Add folder',
    body: `<p>Point VirtDeck at a folder on the host that holds ISO images — e.g. a download folder or an NFS mount. Files stay where they are; nothing is copied.</p>
      <div class="field"><label>Folder on the host</label><input class="input mono" name="path" placeholder="/srv/isos" required></div>
      <label class="check"><input type="checkbox" name="create"> Create the folder if it doesn't exist</label>
      <div class="help">Registered as an autostarted libvirt storage pool, so it's available after reboots. Removing it from the library never deletes files.</div>`,
    onSubmit: (v) => POST('/api/isolib/folders', { path: v.path, create: v.create }),
  });
  if (r) toast(`Added ${r.pool}`, 'ok');
  return r;
}

async function downloadIso(pool) {
  const r = await modal({ title: 'Download from URL', submit: 'Start download',
    body: `<p>The server downloads the file directly into <b>${esc(pool)}</b>. Progress appears under Downloads.</p>
      <div class="field"><label>URL</label><input class="input" name="url" type="url" placeholder="https://cdimage.debian.org/…/debian-12-netinst.iso" required></div>
      <div class="field"><label>Save as</label><input class="input" name="name" placeholder="Defaults to the file name in the URL"></div>`,
    onSubmit: (v) => POST(`/api/pools/${enc(pool)}/download`, v) });
  if (r) { toast('Download started', 'ok'); location.hash = '#/jobs'; }
}

/* --------------------------------------------------------------- new VM */
async function createVmWizard() {
  const [lib, pools, nets, hostBridges] = await Promise.all([loadIsoLib(), GET('/api/pools'), GET('/api/networks'), GET('/api/hostnet/bridges').catch(() => [])]).catch((e) => { toast(e.message, 'bad'); throw e; });
  const h = S.host || (await GET('/api/host'));
  const maxMem = Math.floor(h.mem_total / 1048576);
  const activePools = pools.filter((p) => p.active);
  const defNet = nets.find((n) => n.name === 'default' && n.active) || nets.find((n) => n.active);
  const r = await modal({
    title: 'New virtual machine', submit: 'Create machine', wide: true,
    body: `
      <div class="row2">
        <div class="field"><label>Name</label><input class="input" name="name" placeholder="e.g. debian-web" required pattern="[A-Za-z0-9][A-Za-z0-9._-]*"></div>
        <div class="field"><label>Description</label><input class="input" name="description" placeholder="Optional"></div>
      </div>
      <div class="field"><label>Guest OS</label><div class="choice">
        <label><input type="radio" name="os" value="linux" checked><b>Linux / BSD</b><span>virtio disk, net & GPU</span></label>
        <label><input type="radio" name="os" value="windows"><b>Windows</b><span>SATA, e1000e, Hyper-V</span></label>
        <label><input type="radio" name="os" value="other"><b>Other</b><span>virtio defaults</span></label>
      </div></div>
      <div class="sec-label">Install media</div>
      ${isoPickerHtml(lib)}
      <label class="check"><input type="checkbox" name="auto_eject"><span>Eject the ISO automatically when the installer reboots <span class="faint">— so it doesn't start the installer again</span></span></label>
      <div class="row2">
        <div class="field"><label>vCPUs</label><div class="slider-row"><input type="range" name="vcpus" min="1" max="${h.cpus}" value="${Math.min(2, h.cpus)}"><output>${Math.min(2, h.cpus)}</output></div></div>
        <div class="field"><label>Memory</label><div class="slider-row"><input type="range" name="memory" min="512" max="${maxMem}" step="256" value="${Math.min(2048, maxMem)}"><output>${bytes(Math.min(2048, maxMem) * 1048576)}</output></div></div>
      </div>
      <div class="row3">
        <div class="field"><label>Disk size (GiB)</label><input class="input" type="number" name="disk_size" value="20" min="0" step="1"><div class="help">0 = no disk</div></div>
        <div class="field"><label>Storage pool</label><select class="input" name="pool">${activePools.map((p) => `<option ${p.name === 'default' ? 'selected' : ''}>${esc(p.name)}</option>`).join('') || '<option value="">(no active pools)</option>'}</select>
          <div class="help">${activePools[0] ? bytes(activePools.find((p) => p.name === 'default')?.available ?? activePools[0].available) + ' free' : ''}</div></div>
        <div class="field"><label>Network</label><select class="input" name="network">
          ${nets.map((n) => `<option value="network:${esc(n.name)}" ${defNet && n.name === defNet.name ? 'selected' : ''}>${esc(n.name)} (${esc(n.mode)})${n.active ? '' : ' — inactive'}</option>`).join('')}
          ${hostBridges.map((b) => `<option value="bridge:${esc(b)}">Host bridge ${esc(b)} (LAN)</option>`).join('')}<option value="">No network</option></select>
          <div class="help">${hostBridges.length ? '' : 'Create a host bridge under Host network to put VMs on your LAN.'}</div></div>
      </div>
      <div class="field"><label>Firmware</label><div class="choice">
        <label><input type="radio" name="firmware" value="bios" checked><b>BIOS</b><span>SeaBIOS, most compatible</span></label>
        <label><input type="radio" name="firmware" value="uefi"><b>UEFI</b><span>OVMF — needed for Win 11</span></label>
      </div></div>
      <div class="field"><label>If the guest ignores Reboot / Shut down</label><select class="input" name="power_fallback">
        <option value="ask">Tell me and offer Force (safe default)</option><option value="force">Force reset / power off after 90 s</option></select>
        <div class="help">Installers and minimal guests often ignore ACPI. VirtDeck always tries the guest agent, ACPI and Ctrl+Alt+Del first.</div></div>
      <label class="check"><input type="checkbox" name="start" checked> Start after creation</label>
      <label class="check"><input type="checkbox" name="autostart"> Start automatically on host boot</label>`,
    onMount: (form) => {
      $$('input[type=range]', form).forEach((r) => (r.oninput = () => (r.nextElementSibling.textContent = r.name === 'memory' ? bytes(r.value * 1048576) : r.value)));
      mountIsoPicker(form);
      form.os.forEach?.((r) => (r.onchange = () => { if (r.value === 'windows' && r.checked) { form.disk_size.value = Math.max(+form.disk_size.value, 64); form.memory.value = Math.max(+form.memory.value, 4096); form.memory.oninput(); } }));
    },
    onSubmit: (v) => {
      if (!v.name.trim()) throw new Error('Name is required');
      const iso = isoValue(v);
      if (v.iso_loc === '__path__' && !iso) throw new Error('Enter the path to the ISO, or pick a location');
      const { iso_loc, iso_path, __none, ...rest } = v; // eslint-disable-line no-unused-vars
      return POST('/api/domains', { ...rest, iso, name: v.name.trim(), vcpus: +v.vcpus, memory: +v.memory, disk_size: +v.disk_size })
        .then((res) => ({ ...res, started: !!v.start }));
    },
  });
  if (r && r.uuid) { toast('Machine created', 'ok'); location.hash = `#/machines/${r.uuid}${r.started ? '/console' : ''}`; }
}

/* ---------------------------------------------------------------- storage */
async function viewStorage(first) {
  S.pools = await GET('/api/pools');
  renderNav();
  if (!S.selPool || !S.pools.find((p) => p.name === S.selPool)) S.selPool = current.params[0] || (S.pools.find((p) => p.name === 'default') || S.pools[0])?.name;
  if (first) {
    $('#view').innerHTML = `<div class="page-head"><div><h1>Storage</h1><div class="sub">Storage pools, disk images and ISOs</div></div><div class="spacer"></div>
      <button class="btn" id="iso-add">${icon('disc', 15)} Add ISO folder</button>
      <button class="btn" id="pool-new">${icon('plus')} New pool</button></div><div id="isolib"></div><div class="sec-label" style="margin-top:22px">Storage pools</div><div id="pools"></div><div id="vols"></div>`;
    $('#iso-add').onclick = async () => { if (await addIsoFolder()) refresh(); };
    $('#pool-new').onclick = async () => {
      const r = await modal({ title: 'New directory pool', submit: 'Create pool',
        body: `<div class="field"><label>Name</label><input class="input" name="name" placeholder="isos" required></div>
          <div class="field"><label>Directory</label><input class="input" name="path" placeholder="/var/lib/libvirt/isos" required><div class="help">Created if missing. Pool is started and set to autostart.</div></div>`,
        onSubmit: (v) => POST('/api/pools', v) });
      if (r) { toast('Pool created', 'ok'); S.selPool = r.name; refresh(); }
    };
  }
  await drawIsoLib();
  $('#pools').innerHTML = S.pools.length ? `<div class="pool-grid">${S.pools.map((p) => {
    const u = pct(p.allocation, p.capacity);
    return `<div class="card pool ${p.name === S.selPool ? 'sel' : ''}" data-pool="${esc(p.name)}">
      <div class="top"><div class="ico-box">${icon('disk', 16)}</div><div style="flex:1;min-width:0"><div class="n">${esc(p.name)}</div><div class="faint" style="font-size:12px">${esc(p.type)} · ${p.volumes} volumes</div></div>
        <span class="badge ${p.active ? 'active' : ''}">${p.active ? 'active' : 'inactive'}</span>
        <button class="btn sm icon ghost" data-pm="${esc(p.name)}">${icon('more', 15)}</button></div>
      <div class="path" title="${esc(p.path)}">${esc(p.path || '')}</div>${p.error ? `<div class="iso-warn" style="margin:-6px 0 10px">${icon('warn', 13)} ${esc(p.error)}</div>` : ''}
      <div class="bar ${barColor(u)}"><i style="width:${u}%"></i></div>
      <div class="nums"><span>${bytes(p.allocation)} used</span><span>${bytes(p.available)} free</span></div></div>`;
  }).join('')}</div>` : `<div class="card empty">${icon('disk', 34)}<h3>No storage pools</h3><div>Create a directory pool such as <code>/var/lib/libvirt/images</code>.</div></div>`;
  $$('[data-pool]').forEach((c) => (c.onclick = (e) => {
    const m = e.target.closest('[data-pm]');
    const p = S.pools.find((x) => x.name === c.dataset.pool);
    if (m) {
      e.stopPropagation();
      const A = (a, msg) => () => run(() => POST(`/api/pools/${enc(p.name)}/action/${a}`), msg);
      return menu(m, [
        p.active ? { label: 'Stop', icon: 'stop', run: A('stop', 'Pool stopped') } : { label: 'Start', icon: 'play', run: A('start', 'Pool started') },
        { label: 'Refresh', icon: 'refresh', run: A('refresh', 'Pool refreshed') },
        { label: p.autostart ? 'Disable autostart' : 'Enable autostart', icon: 'bolt', run: A(p.autostart ? 'autostart-off' : 'autostart-on', 'Autostart updated') },
        '-',
        { label: 'Remove pool…', icon: 'trash', danger: true, run: async () => { if (await confirmBox('Remove pool?', `Remove pool <b>${esc(p.name)}</b> from libvirt. Files in <code>${esc(p.path)}</code> are <b>not</b> deleted.`, 'Remove')) A('delete', 'Pool removed')(); } },
      ]);
    }
    S.selPool = p.name; viewStorage(false);
  }));
  await drawVolumes(first);
}

async function drawIsoLib() {
  const lib = await loadIsoLib();
  const el = $('#isolib');
  if (!el) return;
  const folders = lib.folders.filter((f) => f.count || f.pool.startsWith('iso'));
  el.innerHTML = `<div class="card"><div class="card-head"><h3>ISO library</h3><span class="faint" style="font-size:12px">${lib.isos.length} image${lib.isos.length === 1 ? '' : 's'} in ${folders.length} folder${folders.length === 1 ? '' : 's'} · files copied into these folders appear automatically</span><div class="spacer"></div>
    <button class="btn sm" id="iso-rescan">${icon('refresh', 14)} Rescan</button></div>
    ${folders.length ? folders.map((f) => `<div class="iso-folder">
      <div class="iso-folder-head"><div class="ico-box">${icon('disc', 16)}</div>
        <div style="flex:1;min-width:0"><div class="mono" style="font-size:13px;font-weight:600">${esc(f.path)}</div>
          <div class="faint" style="font-size:12px">pool ${esc(f.pool)} · ${f.count} ISO${f.count === 1 ? '' : 's'}${f.active ? '' : ' · <span style="color:var(--amber)">inactive</span>'}</div>
          ${f.error ? `<div class="iso-warn">${icon('warn', 13)} libvirt: ${esc(f.error)}</div>` : ''}${f.scan_error ? `<div class="iso-warn">${icon('warn', 13)} ${esc(f.scan_error)}</div>` : ''}</div>
        <div class="btn-group"><button class="btn sm" data-iup="${esc(f.pool)}" ${f.active ? '' : 'disabled'}>${icon('upload', 14)} Upload</button>
          <button class="btn sm" data-idl="${esc(f.pool)}" ${f.active ? '' : 'disabled'}>${icon('link', 14)} From URL</button>
          ${f.pool !== 'default' ? `<button class="btn sm icon ghost" data-irm="${esc(f.pool)}" title="Remove from library (files are kept)">${icon('x', 14)}</button>` : ''}</div></div>
      ${f.count ? `<div class="iso-files">${lib.isos.filter((i) => i.pool === f.pool).map((i) => `<span class="iso-file" title="${esc(i.path)}">${icon('disc', 12)} ${esc(i.name)} <span class="faint">${bytes(i.size)}</span>${i.in_drives?.length ? `<button type="button" class="iso-eject" data-ie="${esc(i.path)}" data-in="${esc(i.name)}" title="In a drive of: ${esc(i.in_drives.map((x) => x.name).join(', '))} — click to eject it everywhere">${icon('eject', 11)} ${i.in_drives.length}</button>` : ''}</span>`).join('')}</div>` : ''}
    </div>`).join('') : `<div class="empty" style="padding:30px">${icon('disc', 30)}<h3>No ISO folders</h3><div>Add a folder on the host that holds ISO images, or upload into a pool below.</div></div>`}</div>`;
  $('#iso-rescan').onclick = async () => { await drawIsoLib(); toast(`Found ${S.isoLib.isos.length} ISOs`, 'ok'); };
  $$('[data-iup]', el).forEach((b) => (b.onclick = () => uploadIso({ name: b.dataset.iup }, `/api/pools/${enc(b.dataset.iup)}`)));
  $$('[data-idl]', el).forEach((b) => (b.onclick = () => downloadIso(b.dataset.idl)));
  $$('[data-ie]', el).forEach((b) => (b.onclick = () => ejectIsoEverywhere(b.dataset.ie, b.dataset.in)));
  $$('[data-irm]', el).forEach((b) => (b.onclick = async () => {
    if (await confirmBox('Remove from ISO library?', `Stop using <b>${esc(b.dataset.irm)}</b>. The folder and its files are <b>not</b> deleted. Machines that use these ISOs keep working.`, 'Remove', false))
      run(() => api('DELETE', `/api/isolib/folders/${enc(b.dataset.irm)}`), 'Folder removed from library');
  }));
}

async function drawVolumes() {
  const p = S.pools.find((x) => x.name === S.selPool);
  const el = $('#vols');
  if (!p) { el.innerHTML = ''; return; }
  const vols = p.active ? await GET(`/api/pools/${enc(p.name)}/volumes`) : [];
  el.innerHTML = `<div class="card"><div class="card-head"><h3>${esc(p.name)} <span class="faint" style="font-weight:400">· volumes</span></h3><div class="spacer"></div>
    <div class="btn-group"><button class="btn sm" id="v-up" ${p.active ? '' : 'disabled'}>${icon('upload', 14)} Upload</button>
    <button class="btn sm" id="v-dl" ${p.active ? '' : 'disabled'}>${icon('link', 14)} From URL</button>
    <button class="btn sm primary" id="v-new" ${p.active ? '' : 'disabled'}>${icon('plus', 14)} New disk</button></div></div>
    ${!p.active ? '<div class="empty">Pool is inactive. Start it from the ⋯ menu.</div>' : vols.length ? `<div class="table-wrap"><table class="t">
      <thead><tr><th>Name</th><th>Format</th><th>Size</th><th class="hide-sm">On disk</th><th class="hide-sm">Used by</th><th></th></tr></thead><tbody>
      ${vols.map((v) => `<tr><td><div class="name-cell"><div class="ico-box">${icon(v.name.toLowerCase().endsWith('.iso') ? 'disc' : 'disk', 15)}</div><div style="min-width:0"><div class="n">${esc(v.name)}</div><div class="s mono" style="font-size:11px">${esc(v.path)}</div></div></div></td>
        <td><span class="badge raw">${esc(v.format || '—')}</span></td><td class="num">${bytes(v.capacity)}</td><td class="num hide-sm">${bytes(v.allocation)}</td>
        <td class="hide-sm">${v.used_by.map((n) => `<span class="badge accent raw">${esc(n)}</span>`).join(' ') || '<span class="faint">—</span>'}</td>
        <td class="actions">${v.used_by.length && v.name.toLowerCase().endsWith('.iso') ? `<button class="btn sm" data-ve="${esc(v.path)}" data-vn="${esc(v.name)}" title="Take it out of the machines that have it inserted">${icon('eject', 13)} Eject…</button> ` : ''}${v.format === 'qcow2' || v.format === 'raw' ? `<button class="btn sm ghost" data-rs="${esc(v.name)}" data-cap="${v.capacity}">Resize</button>` : ''}
          <button class="btn sm icon danger" data-vd="${esc(v.name)}" ${v.used_by.length ? 'disabled title="In use"' : ''}>${icon('trash', 14)}</button></td></tr>`).join('')}
      </tbody></table></div>` : `<div class="empty">${icon('disc', 32)}<h3>Empty pool</h3><div>Upload an ISO or create a disk image.</div></div>`}</div>`;
  if (!p.active) return;
  const base = `/api/pools/${enc(p.name)}`;
  $('#v-new').onclick = async () => {
    const r = await modal({ title: 'New disk image', submit: 'Create',
      body: `<div class="field"><label>Name</label><input class="input" name="name" placeholder="data.qcow2" required></div>
        <div class="row2"><div class="field"><label>Size (GiB)</label><input class="input" type="number" name="size" value="20" min="1" required></div>
        <div class="field"><label>Format</label><select class="input" name="format"><option>qcow2</option><option>raw</option></select></div></div>`,
      onSubmit: (v) => POST(`${base}/volumes`, { ...v, size: +v.size }) });
    if (r) { toast('Disk created', 'ok'); refresh(); }
  };
  $('#v-dl').onclick = () => downloadIso(p.name);
  $('#v-up').onclick = () => uploadIso(p, base);
  $$('[data-ve]', el).forEach((b) => (b.onclick = () => ejectIsoEverywhere(b.dataset.ve, b.dataset.vn)));
  $$('[data-vd]', el).forEach((b) => (b.onclick = async () => {
    if (await confirmBox('Delete volume?', `Permanently delete <b>${esc(b.dataset.vd)}</b>? This cannot be undone.`, 'Delete'))
      run(() => api('DELETE', `${base}/volumes/${enc(b.dataset.vd)}`), 'Volume deleted');
  }));
  $$('[data-rs]', el).forEach((b) => (b.onclick = async () => {
    const cur = Math.ceil(+b.dataset.cap / 2 ** 30);
    const r = await modal({ title: `Resize ${b.dataset.rs}`, submit: 'Resize',
      body: `<p>Disks can only grow. Grow the partition/filesystem inside the guest afterwards.</p><div class="field"><label>New size (GiB)</label><input class="input" type="number" name="size" min="${cur}" value="${cur + 10}"></div>`,
      onSubmit: (v) => POST(`${base}/volumes/${enc(b.dataset.rs)}/resize`, { size: +v.size }) });
    if (r) { toast('Disk resized', 'ok'); refresh(); }
  }));
}

function uploadIso(p, base) {
  modal({ title: `Upload to ${p.name}`, submit: 'Upload', cancel: 'Close',
    body: `<div class="field"><label>File</label><input class="input" type="file" name="file" style="padding-top:6px" accept=".iso,.img,.qcow2,.raw" required></div>
      <div class="field"><label>Save as</label><input class="input" name="name" placeholder="Defaults to the file name"></div>
      <div id="up-prog" hidden><div class="progress-row"><div class="bar"><i style="width:0%"></i></div><span class="mono" id="up-pct">0%</span></div><div class="help" id="up-info" style="margin-top:6px"></div></div>`,
    onSubmit: (v, form) => new Promise((resolve, reject) => {
      const file = form.file.files[0];
      if (!file) return reject(new Error('Choose a file'));
      const name = (v.name || file.name).trim();
      const xhr = new XMLHttpRequest();
      xhr.open('PUT', `${base}/upload?name=${enc(name)}`);
      xhr.setRequestHeader('X-VirtDeck', '1');
      xhr.setRequestHeader('Content-Type', 'application/octet-stream');
      $('#up-prog').hidden = false;
      const t0 = Date.now();
      xhr.upload.onprogress = (e) => {
        const p2 = pct(e.loaded, e.total);
        $('#up-prog i').style.width = `${p2}%`;
        $('#up-pct').textContent = `${p2.toFixed(0)}%`;
        $('#up-info').textContent = `${bytes(e.loaded)} of ${bytes(e.total)} · ${bytes(e.loaded / ((Date.now() - t0) / 1000 || 1))}/s`;
      };
      xhr.onload = () => {
        let d = {}; try { d = JSON.parse(xhr.responseText); } catch { /* */ }
        if (xhr.status >= 200 && xhr.status < 300) { toast(`Uploaded ${name}`, 'ok'); refresh(); resolve(d); }
        else reject(new Error(d.error || `Upload failed (${xhr.status})`));
      };
      xhr.onerror = () => reject(new Error('Network error during upload'));
      xhr.send(file);
    }),
  });
}

/* ---------------------------------------------------------------- jobs */
async function viewJobs(first) {
  S.jobs = await GET('/api/jobs');
  renderNav();
  if (first) $('#view').innerHTML = `<div class="page-head"><div><h1>Downloads</h1><div class="sub">Server-side downloads into storage pools</div></div></div><div class="card" id="live"></div>`;
  $('#live').innerHTML = S.jobs.length ? `<div class="card-body"><div class="list">${S.jobs.map((j) => {
    const p = pct(j.done, j.total);
    return `<div class="list-item"><div class="ico-box">${icon(j.status === 'done' ? 'check' : j.status === 'error' ? 'x' : 'jobs', 16)}</div>
      <div class="grow"><div class="t1">${esc(j.name)} <span class="faint" style="font-weight:400">→ ${esc(j.pool)}</span></div>
        ${j.status === 'running' ? `<div class="progress-row" style="margin:6px 0 2px"><div class="bar"><i style="width:${p}%"></i></div><span class="mono" style="font-size:12px">${p.toFixed(0)}%</span></div><div class="t2">${bytes(j.done)} of ${bytes(j.total)}</div>`
          : j.status === 'error' ? `<div style="color:var(--red);font-size:12.5px">${esc(j.error)}</div>` : `<div class="t2">${bytes(j.total)} · ${esc(j.url)}</div>`}</div>
      <span class="badge ${j.status === 'done' ? 'running' : j.status}">${j.status}</span>
      ${j.status !== 'running' ? `<button class="btn sm icon ghost" data-jc="${j.id}">${icon('x', 14)}</button>` : ''}</div>`;
  }).join('')}</div></div>` : `<div class="empty">${icon('jobs', 34)}<h3>No downloads</h3><div>Use “From URL” on the Storage page to fetch an ISO directly to the server.</div></div>`;
  $$('[data-jc]').forEach((b) => (b.onclick = () => run(() => api('DELETE', `/api/jobs/${b.dataset.jc}`))));
}

/* ------------------------------------------------- eject an ISO everywhere */
async function ejectIsoEverywhere(path, name) {
  const lib = await loadIsoLib();
  const drives = lib.isos.find((i) => i.path === path)?.in_drives || [];
  if (!drives.length) { toast(`${name} isn't inserted in any machine`); refresh(); return; }
  const r = await modal({
    title: `Eject ${name}`, submit: 'Eject everywhere',
    body: `<p>This image is in a drive of ${drives.length === 1 ? 'this machine' : 'these machines'}:</p>
      <ul class="plain">${drives.map((x) => `<li><b>${esc(x.name)}</b> <span class="faint">drive ${esc(x.target)}${x.active ? ' · running' : ''}</span></li>`).join('')}</ul>
      <label class="check"><input type="checkbox" name="force"> Force, even if a guest has locked its drive</label>`,
    onSubmit: async (v) => {
      const res = await POST('/api/isolib/eject', { path, scope: 'auto', force: !!v.force });
      if (res.failed) throw new Error(`Ejected ${res.ejected}, but not from: ${res.results.filter((x) => !x.ok).map((x) => `${x.name} (${x.target}) — ${x.error}`).join('; ')}`);
      return res;
    },
  });
  if (r) { toast(`Ejected from ${r.ejected} drive${r.ejected === 1 ? '' : 's'}`, 'ok'); refresh(); }
}

/* -------------------------------------------------------------------- USB */
function usbBadges(u) {
  return `${u.live ? '<span class="badge running" title="Plugged into the running machine">attached</span>' : ''}`
    + `${u.config ? `<span class="badge accent" title="In the saved configuration: connected at every start${u.startup === 'optional' ? ' (when plugged in)' : ''}">saved</span>` : ''}`
    + `${!u.present ? '<span class="badge paused" title="Not plugged into the host right now">not plugged in</span>' : ''}`;
}

/* ------------------------------------------------------- machine NICs */
const NIC_TYPE_LABEL = { network: 'virtual network', bridge: 'host bridge', direct: 'macvtap' };
const NIC_MODELS = {
  virtio: 'virtio — fastest, needs virtio drivers (Linux/BSD built in; Windows: virtio-win)',
  e1000e: 'e1000e — Intel 82574, works in Windows without extra drivers',
  e1000: 'e1000 — Intel 82540, for very old guests',
  rtl8139: 'rtl8139 — Realtek, maximum compatibility, slow',
  vmxnet3: 'vmxnet3 — VMware paravirtual, for appliances that expect it',
};

function nicLabel(n) {
  return `${esc(n.source || '?')} <span class="faint" style="font-weight:400">· ${esc(NIC_TYPE_LABEL[n.type] || n.type)}${n.mode && n.mode !== 'bridge' ? ` (${esc(n.mode)})` : ''} · ${esc(n.model || '')}${n.queues ? ` · ${n.queues} queues` : ''}</span>`;
}

function nicCardHtml(d) {
  const rows = d.nic_rows || [];
  const pend = (p) => Object.entries(p).map(([k, v]) => `${k === 'mac' ? 'MAC' : k} → ${esc(v)}`).join(', ');
  return `<div class="card mt"><div class="card-head"><h3>Network</h3><div class="spacer"></div>
      ${d.persistent || d.active ? `<button class="btn sm" data-nic-add>${icon('plus', 13)} Add interface</button>` : ''}</div>
    <div class="card-body" style="padding-top:4px;padding-bottom:4px"><div class="list">
    ${rows.map((n) => `<div class="list-item"><div class="ico-box" style="${n.in_live && n.link === 'up' ? 'color:var(--green)' : ''}">${icon(n.type === 'bridge' ? 'bridge' : n.type === 'direct' ? 'port' : 'net', 16)}</div>
      <div class="grow"><div class="t1">${nicLabel(n)}
          ${n.link === 'down' ? ' <span class="badge paused raw">cable unplugged</span>' : ''}
          ${n.in_live && !n.in_config && d.persistent ? ' <span class="badge raw" title="Will be gone after a restart">running only</span>' : ''}
          ${!n.in_live && d.active ? ' <span class="badge accent raw" title="Added to the configuration; appears after a restart">after restart</span>' : ''}</div>
        <div class="t2">${esc(n.mac || '')}${n.target ? ` · ${esc(n.target)}` : ''}</div>
        ${Object.keys(n.pending || {}).length ? `<div class="nic-pending">${icon('restore', 12)} after restart: ${pend(n.pending)}</div>` : ''}</div>
      <div class="nic-ips">${(n.ips || []).map((ip) => `<span class="ip">${esc(ip)}</span>`).join('') || (d.active && n.in_live ? '<span class="faint" style="font-size:12px">no lease</span>' : '')}</div>
      ${n.editable ? `<button class="btn sm" data-nic-edit="${esc(n.mac)}">Edit</button>
        <button class="btn sm icon danger" data-nic-rm="${esc(n.mac)}" title="Remove interface">${icon('trash', 13)}</button>`
        : '<span class="faint" style="font-size:12px" title="Edit this one in the XML tab">XML only</span>'}</div>`).join('')
      || `<div class="list-item faint">No network interfaces — add one to connect this machine.</div>`}
    </div></div></div>`;
}

function bindNicCard(d, el) {
  const add = $('[data-nic-add]', el);
  if (add) add.onclick = () => nicEditor(d);
  $$('[data-nic-edit]', el).forEach((b) => (b.onclick = () => nicEditor(d, (d.nic_rows || []).find((n) => n.mac === b.dataset.nicEdit))));
  $$('[data-nic-rm]', el).forEach((b) => (b.onclick = () => nicRemove(d, (d.nic_rows || []).find((n) => n.mac === b.dataset.nicRm))));
}

function nicResultToast(r, okMsg) {
  if (r.notes && r.notes.length) r.notes.forEach((m) => toast(m, ''));
  else toast(okMsg, 'ok');
}

async function nicEditor(d, n = null) {
  let src;
  try { src = await GET('/api/nic-sources'); } catch (e) { return toast(e.message, 'bad'); }
  const editing = !!n;
  // While a change is pending, edit what the machine will have after the restart.
  const cur = n ? { ...n, ...(n.pending || {}) } : { type: src.networks.length ? 'network' : 'bridge', model: 'virtio', link: 'up' };
  if (!editing && !src.networks.length && !src.bridges.length) cur.type = 'direct';
  const scoped = d.active && d.persistent;
  const opt = (v, label, sel) => `<option value="${esc(v)}" ${sel ? 'selected' : ''}>${label}</option>`;
  const lists = {
    network: src.networks.map((x) => opt(x.name, `${esc(x.name)} (${esc(x.mode)})${x.active ? '' : ' — inactive'}`, cur.type === 'network' && cur.source === x.name)).join(''),
    bridge: src.bridges.map((x) => opt(x.name, `${esc(x.name)}${x.addresses.length ? ` · ${esc(x.addresses[0])}` : ''}`, cur.type === 'bridge' && cur.source === x.name)).join(''),
    direct: src.devices.map((x) => opt(x.name, `${esc(x.name)} · ${esc(x.driver || x.kind)}${x.speed ? ` · ${linkSpeed(x.speed)}` : ''}${x.carrier ? '' : ' · no link'}`, cur.type === 'direct' && cur.source === x.name)).join(''),
  };
  // keep the current source selectable even if it's gone from the host
  if (editing && cur.source && !lists[cur.type].includes(`value="${esc(cur.source)}"`)) lists[cur.type] = opt(cur.source, `${esc(cur.source)} (not found)`, true) + lists[cur.type];
  const empty = { network: 'No virtual networks — create one under Virtual networks', bridge: 'No host bridges — create one under Host network', direct: 'No free host interfaces' };
  const r = await modal({
    title: editing ? `Edit interface ${n.mac}` : `Add network interface · ${d.name}`, submit: editing ? 'Save' : 'Add interface', wide: true,
    body: `
      <div class="field"><label>Connect to</label><div class="choice">
        <label><input type="radio" name="type" value="network" ${cur.type === 'network' ? 'checked' : ''}><b>Virtual network</b><span>libvirt NAT / isolated network</span></label>
        <label><input type="radio" name="type" value="bridge" ${cur.type === 'bridge' ? 'checked' : ''}><b>Host bridge</b><span>straight onto a LAN via a bridge</span></label>
        <label><input type="radio" name="type" value="direct" ${cur.type === 'direct' ? 'checked' : ''}><b>Direct (macvtap)</b><span>on a physical port, no bridge</span></label>
      </div></div>
      ${['network', 'bridge', 'direct'].map((t) => `<div class="field" data-src="${t}" ${cur.type === t ? '' : 'hidden'}><label>${{ network: 'Network', bridge: 'Bridge', direct: 'Host interface' }[t]}</label>
        ${lists[t] ? `<select class="input" name="src_${t}">${lists[t]}</select>` : `<div class="faint">${empty[t]}</div>`}</div>`).join('')}
      <div class="field" data-src="direct" ${cur.type === 'direct' ? '' : 'hidden'}><label>macvtap mode</label><select class="input" name="mode">
        ${opt('bridge', 'bridge — VMs on this port can reach each other (the host can\'t reach them over this port)', (cur.mode || 'bridge') === 'bridge')}
        ${opt('vepa', 'vepa — all traffic goes via the external switch', cur.mode === 'vepa')}
        ${opt('private', 'private — VMs on this port are isolated from each other', cur.mode === 'private')}
        ${opt('passthrough', 'passthrough — this VM owns the port exclusively', cur.mode === 'passthrough')}</select></div>
      <div class="row2">
        <div class="field"><label>Model</label><select class="input" name="model">${Object.entries(NIC_MODELS).map(([k, l]) => opt(k, l, cur.model === k)).join('')}</select></div>
        <div class="field" data-virtio><label>Queues (virtio multiqueue)</label><input class="input" type="number" name="queues" min="1" max="${Math.max(1, d.vcpus)}" value="${cur.queues || 1}">
          <div class="help">Up to the vCPU count (${d.vcpus}). Raise it for 10 GbE throughput, e.g. a firewall.</div></div>
      </div>
      <div class="field"><label>MAC address</label><div style="display:flex;gap:8px"><input class="input mono" name="mac" value="${esc(cur.mac || '')}" placeholder="automatic (52:54:00:…)">
        <button type="button" class="btn" data-mac-gen title="Generate a new one">${icon('refresh', 14)}</button></div></div>
      <label class="check"><input type="checkbox" name="link_up" ${cur.link !== 'down' ? 'checked' : ''}> Connected <span class="faint">— untick to “unplug the cable” without removing the interface</span></label>
      ${scoped ? `<div class="field"><label>Apply</label><select class="input" name="scope">
        <option value="auto">Now and after restarts</option>
        <option value="live">Now only — back to the saved setting after a restart</option>
        <option value="config">After the next restart only</option></select>
        <div class="help">Link state and switching to another network/bridge apply instantly. Model, MAC, queues or connection type apply after a restart.</div></div>` : ''}`,
    onMount: (f) => {
      const sync = () => {
        const t = f.querySelector('input[name=type]:checked').value;
        $$('[data-src]', f).forEach((x) => (x.hidden = x.dataset.src !== t));
        $('[data-virtio]', f).hidden = f.model.value !== 'virtio';
      };
      f.addEventListener('change', sync);
      sync();
      $('[data-mac-gen]', f).onclick = () => { const h = () => Math.floor(Math.random() * 256).toString(16).padStart(2, '0'); f.mac.value = `52:54:00:${h()}:${h()}:${h()}`; };
    },
    onSubmit: (v) => {
      const type = v.type;
      const source = v[`src_${type}`];
      if (!source) throw new Error(empty[type]);
      const spec = { type, source, model: v.model, link: v.link_up ? 'up' : 'down', scope: v.scope || 'auto' };
      if (type === 'direct') spec.mode = v.mode;
      if (v.model === 'virtio' && +v.queues > 1) spec.queues = +v.queues;
      if (v.mac.trim()) spec.mac = v.mac.trim().toLowerCase();
      return editing ? api('PUT', `/api/domains/${d.uuid}/nics/${enc(n.mac)}`, spec) : POST(`/api/domains/${d.uuid}/nics`, spec);
    },
  });
  if (r) { nicResultToast(r, editing ? 'Interface updated' : 'Interface added'); navigate(); }
}

async function nicRemove(d, n) {
  const scoped = d.active && d.persistent;
  const r = await modal({
    title: 'Remove network interface?', submit: 'Remove', danger: true,
    body: `<p>Remove <b>${esc(n.source)}</b> (${esc(n.mac)}) from <b>${esc(d.name)}</b>.${d.active ? ' The guest sees the NIC disappear, like pulling a card out.' : ''}</p>
      ${scoped ? `<div class="field"><label>Apply</label><select class="input" name="scope">
        <option value="auto">Now and after restarts</option><option value="live">Now only</option><option value="config">After the next restart only</option></select></div>` : ''}`,
    onSubmit: (v) => api('DELETE', `/api/domains/${d.uuid}/nics/${enc(n.mac)}?scope=${enc(v.scope || 'auto')}`),
  });
  if (r) { nicResultToast(r, 'Interface removed'); navigate(); }
}

function usbCardHtml(d) {
  const list = d.usb || [];
  return `<div class="card mt"><div class="card-head"><h3>USB devices</h3><div class="spacer"></div>
    <button class="btn sm" data-usb-add>${icon('plus', 14)} Add device</button></div>
    <div class="card-body" style="padding-top:4px;padding-bottom:4px"><div class="list">
    ${list.map((u, i) => `<div class="list-item"><div class="ico-box">${icon('usb', 16)}</div>
      <div class="grow"><div class="t1">${esc(u.label || 'USB device')} <span class="faint mono" style="font-weight:400;font-size:12px">${esc(u.id)}</span></div>
        <div class="usb-badges">${usbBadges(u)}</div></div>
      <button class="btn sm" data-usb-rm="${i}">Detach</button></div>`).join('') || '<div class="list-item faint">No USB devices shared with this machine</div>'}
    </div></div></div>`;
}

async function usbDetach(d, u) {
  if (!u) return;
  const r = await modal({
    title: `Detach ${u.label || u.id}`, submit: 'Detach', danger: !!u.live,
    body: `<p>${u.live ? `Unplug it from <b>${esc(d.name)}</b> now. If the guest is using it (a mounted flash drive, say), unmount or eject it there first or you may lose data.` : `Stop sharing it with <b>${esc(d.name)}</b>.`}</p>
      ${u.live && u.config ? '<label class="check"><input type="checkbox" name="keep"> Keep it assigned for the next start</label>' : ''}`,
    onSubmit: (v) => POST(`/api/domains/${d.uuid}/usb/detach`, {
      vendor: u.vendor, product: u.product, bus: u.live ? u.bus : null, device: u.live ? u.device : null,
      scope: v.keep ? 'live' : 'auto' }),
  });
  if (r) { toast('USB device detached', 'ok'); refresh(); }
}

/* Share a host USB device with a machine. Give `vm` (from a machine page → pick the
   device) or `dev` (from the USB page → pick the machine). */
async function usbShare({ vm = null, dev = null } = {}) {
  let usb, doms;
  try { [usb, doms] = await Promise.all([GET('/api/usb'), vm ? Promise.resolve([vm]) : GET('/api/domains')]); }
  catch (e) { toast(e.message, 'bad'); return; }
  if (!usb.supported) { toast(`This connection can't list USB devices: ${usb.error}`, 'bad'); return; }
  let devs = dev ? usb.devices.filter((x) => x.name === dev.name) : usb.devices.filter((x) => !x.hub);
  if (vm) devs = devs.filter((x) => !x.used_by.some((u) => u.uuid === vm.uuid));
  if (!devs.length) { toast(dev ? 'That device is no longer connected' : 'No other USB devices are connected to the host', ''); return; }
  if (!doms.length) { toast('Create a machine first', ''); return; }
  const note = (x, uuid) => {
    const live = x.used_by.filter((u) => u.live && u.uuid !== uuid);
    const saved = x.used_by.filter((u) => !u.live && u.uuid !== uuid);
    return live.length ? ` — in use by ${live.map((u) => u.name).join(', ')}` : saved.length ? ` — saved in ${saved.map((u) => u.name).join(', ')}` : '';
  };
  const curDev = (f) => (devs.length === 1 && dev ? devs[0] : devs[+f.dev.value]);
  const curVm = (f) => vm || doms.find((m) => m.uuid === f.vm.value);
  const sync = (f) => {
    const m = curVm(f), x = curDev(f);
    $('[data-scope]', f).hidden = !(m.active && m.persistent);
    const holders = x.used_by.filter((u) => u.live && u.uuid !== m.uuid);
    $('[data-move]', f).hidden = !(holders.length && m.active);
    $('[data-holder]', f).textContent = holders.map((u) => u.name).join(', ');
    $('[data-hint]', f).textContent = m.active ? 'The guest sees it appear like a newly plugged-in device.' : 'Saved: it connects the next time the machine starts.';
  };
  const r = await modal({
    title: dev ? `Share ${dev.label}` : `Add a USB device to ${vm.name}`, submit: 'Share',
    body: `${dev ? `<div class="field"><label>Device</label><div class="static">${icon('usb', 14)} <b>${esc(devs[0].label)}</b> <span class="faint mono">${esc(devs[0].id)}</span></div></div>`
      : `<div class="field"><label>Device</label><select class="input" name="dev">${devs.map((x, i) => `<option value="${i}">${esc(x.label)} · ${esc(x.id)} · port ${esc(x.port || `${x.bus}-${x.device}`)}${esc(note(x, vm?.uuid))}</option>`).join('')}</select></div>`}
      ${vm ? `<div class="field"><label>Machine</label><div class="static">${icon('vm', 14)} <b>${esc(vm.name)}</b></div></div>`
      : `<div class="field"><label>Machine</label><select class="input" name="vm">${[...doms].sort((a, b) => b.active - a.active).map((m) => `<option value="${m.uuid}">${esc(m.name)}${m.active ? '' : ' (stopped)'}</option>`).join('')}</select></div>`}
      <div class="field" data-scope hidden><label>Apply</label><select class="input" name="scope">
        <option value="auto">Now and at every start</option><option value="live">Now only</option><option value="config">At the next start only</option></select></div>
      <label class="check" data-move hidden><input type="checkbox" name="move"><span>Take it from <b data-holder></b> <span class="faint">— unplugs it there first; that machine keeps its saved setting</span></span></label>
      <div class="help" data-hint></div>
      <div class="help" style="margin-top:6px">A physical device can serve one running machine at a time. Don't share a disk the host has mounted.</div>`,
    onMount: (f) => { sync(f); ['dev', 'vm'].forEach((n) => f[n]?.addEventListener('change', () => sync(f))); },
    onSubmit: (v, f) => {
      const m = curVm(f), x = curDev(f);
      return POST(`/api/domains/${m.uuid}/usb`, {
        vendor: x.vendor, product: x.product, bus: x.bus, device: x.device,
        scope: $('[data-scope]', f).hidden ? 'auto' : v.scope, move: !!v.move && !$('[data-move]', f).hidden,
      }).catch((e) => { if (e.code === 'usb_busy') { $('[data-move]', f).hidden = false; } throw e; });
    },
  });
  if (r) {
    toast(`${r.live ? 'Attached' : 'Saved for the next start'}${r.moved_from?.length ? ` (taken from ${r.moved_from.join(', ')})` : ''}`, 'ok');
    if (r.config_skipped) toast(`Not saved for the next start: ${r.config_skipped}.`, 'bad');
    refresh();
  }
}

async function viewUsb(first) {
  S.usb = await GET('/api/usb');
  S.usbCount = S.usb.devices.filter((x) => !x.hub).length;
  renderNav();
  if (first) {
    $('#view').innerHTML = `<div class="page-head"><div><h1>USB devices</h1><div class="sub">Plugged into this host — share them with your machines</div></div><div class="spacer"></div>
      <label class="check" style="margin:0"><input type="checkbox" id="usb-hubs" ${S.usbHubs ? 'checked' : ''}> Show hubs</label></div>
      <div class="card" id="live"></div>
      <p class="faint" style="font-size:12px;margin-top:10px">Devices are shared by vendor and product ID, so a saved assignment reconnects after the device is unplugged and plugged back in. A physical device can serve one running machine at a time.</p>`;
    $('#usb-hubs').onchange = (e) => { S.usbHubs = e.target.checked; drawUsb(); };
  }
  drawUsb();
}

function drawUsb() {
  const el = $('#live');
  if (!el) return;
  const r = S.usb;
  if (!r.supported) { el.innerHTML = `<div class="empty">${icon('usb', 34)}<h3>USB devices aren't available</h3><div>${esc(r.error || 'libvirt did not report any USB devices.')}</div></div>`; return; }
  const list = r.devices.filter((x) => S.usbHubs || !x.hub);
  el.innerHTML = list.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Device</th><th class="hide-sm">Port</th><th>Shared with</th><th></th></tr></thead><tbody>
    ${list.map((x, i) => `<tr><td><div class="name-cell"><div class="ico-box">${icon('usb', 16)}</div><div style="min-width:0"><div class="n">${esc(x.label)}${x.hub ? ' <span class="badge">hub</span>' : ''}</div><div class="s mono" style="font-size:11px">${esc(x.id)}</div></div></div></td>
      <td class="hide-sm mono" style="font-size:12px">${esc(x.port || '')} <span class="faint">bus ${x.bus} · dev ${x.device}</span></td>
      <td>${x.used_by.map((u) => `<span class="badge ${u.live ? 'running' : 'accent'}" style="text-transform:none" title="${u.live ? 'Attached to the running machine' : 'Saved in its configuration; not attached right now'}">${esc(u.name)}${u.live ? '' : ' · saved'}</span>`).join(' ') || '<span class="faint">—</span>'}</td>
      <td class="actions"><button class="btn sm" data-us="${i}">Share…</button>${x.used_by.length ? ` <button class="btn sm icon ghost" data-um="${i}" title="More">${icon('more', 15)}</button>` : ''}</td></tr>`).join('')}
    </tbody></table></div>`
    : `<div class="empty">${icon('usb', 34)}<h3>No USB devices</h3><div>Plug a device into the host and it shows up here.</div></div>`;
  $$('[data-us]', el).forEach((b) => (b.onclick = () => usbShare({ dev: list[+b.dataset.us] })));
  $$('[data-um]', el).forEach((b) => (b.onclick = () => {
    const x = list[+b.dataset.um];
    menu(b, x.used_by.map((u) => ({
      label: `Detach from ${u.name}`, icon: 'x',
      run: () => usbDetach({ uuid: u.uuid, name: u.name }, { vendor: x.vendor, product: x.product, bus: x.bus, device: x.device, live: u.live, config: u.config, label: x.label, id: x.id }),
    })));
  }));
}

/* -------------------------------------------------------------- networks */
/* --------------------------------------------------------------- terminal */
// A login prompt on this host in the browser (xterm.js), inspired by Cockpit's Terminal.
// No SSH: VirtDeck's root helper runs login(1) on a pty and the page talks to it over a
// WebSocket — binary frames are terminal bytes, text frames are JSON control messages.
const TERM_THEMES = {
  black: { label: 'Black', theme: { background: '#000000', foreground: '#f2f2f2', cursor: '#f2f2f2', selectionBackground: '#4a5a8a' } },
  dark: { label: 'Dark', theme: { background: '#151822', foreground: '#d8dce8', cursor: '#9aa8ff', selectionBackground: '#3a4470',
    black: '#20232e', red: '#ef6b73', green: '#5fd38d', yellow: '#e8c26a', blue: '#7b9cff', magenta: '#c792ea', cyan: '#5ccfe6', white: '#d8dce8',
    brightBlack: '#5c6377', brightRed: '#ff8a91', brightGreen: '#7ee6a6', brightYellow: '#f5d58a', brightBlue: '#9db6ff', brightMagenta: '#ddb1f5', brightCyan: '#86e1f0', brightWhite: '#ffffff' } },
  light: { label: 'Light', theme: { background: '#f4f5f8', foreground: '#1f2330', cursor: '#4656d6', selectionBackground: '#c5cdf5',
    black: '#1f2330', red: '#c4313b', green: '#1d8a4c', yellow: '#946b00', blue: '#3346c4', magenta: '#8a3fb5', cyan: '#0a7f8f', white: '#d0d3dc',
    brightBlack: '#5c6377', brightRed: '#e0434e', brightGreen: '#23a35a', brightYellow: '#b08300', brightBlue: '#4656d6', brightMagenta: '#a24fd0', brightCyan: '#0f97aa', brightWhite: '#ffffff' } },
  white: { label: 'White', theme: { background: '#ffffff', foreground: '#000000', cursor: '#000000', selectionBackground: '#b4c8ff' } },
};
const termPref = (k, d) => { try { return localStorage.getItem(`vd-term-${k}`) ?? d; } catch { return d; } };
const termSave = (k, v) => { try { localStorage.setItem(`vd-term-${k}`, v); } catch { /* */ } };

function loadAsset(tag, attrs) {
  return new Promise((ok, bad) => {
    const sel = tag === 'script' ? `script[src="${attrs.src}"]` : `link[href="${attrs.href}"]`;
    if (document.querySelector(sel)) return ok();
    const el = Object.assign(document.createElement(tag), attrs);
    el.onload = ok; el.onerror = () => bad(new Error(`Could not load ${attrs.src || attrs.href}`));
    document.head.appendChild(el);
  });
}
async function loadXterm() {
  const v = `?v=${VERSION}`;
  await loadAsset('link', { rel: 'stylesheet', href: `/static/vendor/xterm/xterm.css${v}` });
  await loadAsset('script', { src: `/static/vendor/xterm/xterm.js${v}` });
  await loadAsset('script', { src: `/static/vendor/xterm/addon-fit.js${v}` });
}

async function viewTerminal(first) {
  if (!first) { termStatus(); return; }
  if (!S.host) loadHost().catch(() => {});
  const info = await GET('/api/terminal');
  $('#view').innerHTML = `<div class="page-head"><div><h1>Terminal</h1>
      <div class="sub">A login on this host, in the browser — sign in with a system account (no SSH)</div></div></div>
    ${!info.enabled ? `<div class="callout warn">${icon('warn', 18)}<div><b>The terminal is turned off.</b> Set <span class="mono">TERMINAL=login</span> in <span class="mono">/etc/virtdeck/virtdeck.conf</span> and restart VirtDeck.</div></div>`
      : !info.login ? `<div class="callout bad">${icon('warn', 18)}<div><b>login(1) was not found</b> on this host (looked in /bin, /usr/bin, /sbin, /usr/sbin).</div></div>` : `
    <div class="card term-card"><div class="term-bar">
      <span class="dot" id="term-dot"></span><span id="term-state" class="term-state"></span>
      <code class="term-title" id="term-title"></code><div class="spacer"></div>
      <div class="term-tools">
        <button class="btn sm icon ghost" data-tfont="-1" title="Smaller text">A−</button>
        <span class="faint mono" id="term-size"></span>
        <button class="btn sm icon ghost" data-tfont="1" title="Larger text">A+</button>
        <select class="input sm" id="term-theme" title="Appearance">${Object.entries(TERM_THEMES).map(([k, t]) => `<option value="${k}">${t.label}</option>`).join('')}</select>
        <button class="btn sm" id="term-reset" title="Clear the screen and reset the terminal">Reset</button>
        <button class="btn sm" id="term-conn"></button>
      </div></div>
      <div class="term-host" id="term-host"></div>
      <div class="term-foot faint">Copy: select, then <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>C</kbd> · Paste: <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>V</kbd> · The session keeps running while you use other pages.</div>
    </div>`}`;
  if (!info.enabled || !info.login) return;
  await loadXterm();
  if (!S.term) termCreate();
  const t = S.term;
  $('#term-host').appendChild(t.el);
  $('#term-theme').value = t.themeName;
  $('#term-theme').onchange = (e) => { t.themeName = e.target.value; t.term.options.theme = TERM_THEMES[t.themeName].theme; termSave('theme', t.themeName); termPaint(); };
  $$('[data-tfont]').forEach((b) => (b.onclick = () => {
    const size = Math.max(9, Math.min(28, t.term.options.fontSize + +b.dataset.tfont));
    t.term.options.fontSize = size; termSave('font', size); termFit(); termStatus();
  }));
  $('#term-reset').onclick = () => { t.term.reset(); t.term.focus(); };
  $('#term-conn').onclick = () => (t.state === 'open' || t.state === 'connecting' ? termDisconnect() : termConnect());
  t.ro?.disconnect();
  t.ro = new ResizeObserver(() => termFit());
  t.ro.observe($('#term-host'));
  termPaint();
  requestAnimationFrame(() => { termFit(); if (t.state === 'idle' || t.state === 'closed' && !t.everOpened) termConnect(); t.term.focus(); });
  termStatus();
}

function termCreate() {
  const el = document.createElement('div');
  el.className = 'term-el';
  const themeName = TERM_THEMES[termPref('theme', 'dark')] ? termPref('theme', 'dark') : 'dark';
  const term = new window.Terminal({
    fontFamily: 'ui-monospace, "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace',
    fontSize: +termPref('font', 14) || 14, cursorBlink: true, scrollback: 5000, allowProposedApi: false,
    theme: TERM_THEMES[themeName].theme,
  });
  const fit = new window.FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(el);
  el._vdterm = term; // lets tests read the screen
  S.term = { term, fit, el, themeName, ws: null, state: 'idle', title: '', everOpened: false };
  const enc = new TextEncoder();
  term.onData((d) => { const ws = S.term.ws; if (ws && ws.readyState === 1) ws.send(enc.encode(d)); });
  term.onBinary((d) => { const ws = S.term.ws; if (ws && ws.readyState === 1) ws.send(Uint8Array.from(d, (c) => c.charCodeAt(0))); });
  term.onResize(({ cols, rows }) => { const ws = S.term.ws; if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: 'resize', cols, rows })); });
  term.onTitleChange((title) => { S.term.title = title; termStatus(); });
  term.attachCustomKeyEventHandler((e) => {
    if (e.type !== 'keydown' || !e.ctrlKey || !e.shiftKey) return true;
    if (e.code === 'KeyC') { const sel = term.getSelection(); if (sel) copyText(sel).then((ok) => ok && toast('Copied', 'ok')); return false; }
    if (e.code === 'KeyV') { navigator.clipboard?.readText().then((txt) => txt && term.paste(txt)).catch(() => toast('Paste with your browser menu or middle-click', '')); return false; }
    return true;
  });
}

function termPaint() {
  const t = S.term; if (!t) return;
  const bg = TERM_THEMES[t.themeName].theme.background;
  const host = $('#term-host');
  if (host) host.style.background = bg;
  t.el.style.setProperty('--term-bg', bg);
}

function termFit() {
  const t = S.term;
  if (!t || !t.el.isConnected) return;
  try { t.fit.fit(); } catch { /* hidden */ }
  const sz = $('#term-size'); if (sz) sz.textContent = `${t.term.options.fontSize}px · ${t.term.cols}×${t.term.rows}`;
}

function termConnect() {
  const t = S.term;
  if (!t || t.state === 'open' || t.state === 'connecting') return;
  termFit();
  t.term.reset();
  const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/terminal?cols=${t.term.cols}&rows=${t.term.rows}`);
  ws.binaryType = 'arraybuffer';
  t.ws = ws; t.state = 'connecting'; t.error = '';
  ws.onopen = () => { if (t.ws !== ws) return; t.state = 'open'; t.everOpened = true; termStatus(); renderNav(); t.term.focus(); };
  ws.onmessage = (ev) => {
    if (typeof ev.data !== 'string') { t.term.write(new Uint8Array(ev.data)); return; }
    let m; try { m = JSON.parse(ev.data); } catch { return; }
    if (m.type === 'exit') t.term.write('\r\n\x1b[2m[session ended]\x1b[0m\r\n');
    if (m.type === 'error') { t.error = m.message; t.term.write(`\r\n\x1b[31m${m.message}\x1b[0m\r\n`); }
  };
  ws.onclose = () => { if (t.ws !== ws) return; t.state = 'closed'; t.ws = null; t.title = ''; termStatus(); renderNav(); };
  termStatus();
}

function termDisconnect() {
  const t = S.term; if (!t?.ws) return;
  try { t.ws.close(); } catch { /* */ }
}

function termStatus() {
  const t = S.term; if (!t || !$('#term-state')) return;
  const st = { idle: ['', 'Not connected'], connecting: ['paused', 'Connecting…'], open: ['running', 'Connected'], closed: ['crashed', 'Disconnected'] }[t.state];
  $('#term-dot').className = `dot ${st[0]}`;
  $('#term-state').textContent = t.error && t.state === 'closed' ? `Disconnected — ${t.error}` : st[1];
  $('#term-title').textContent = t.title || '';
  const b = $('#term-conn');
  b.textContent = t.state === 'open' || t.state === 'connecting' ? 'Disconnect' : 'Reconnect';
  b.classList.toggle('primary', t.state === 'closed' || t.state === 'idle');
}

/* ------------------------------------------------------------ kubernetes */
const K8S_STATE = {
  creating: ['Creating', 'accent', 'OpenTofu is creating the network, disks and machines'],
  updating: ['Updating', 'accent', 'OpenTofu is applying changes'],
  destroying: ['Destroying', 'paused', 'OpenTofu is removing the machines'],
  provisioned: ['Installing', 'accent', 'Machines are up; Kubernetes is being installed'],
  bootstrapping: ['Installing', 'accent', 'Waiting for every node to become Ready'],
  ready: ['Ready', 'running', 'All nodes are Ready'],
  failed: ['Failed', 'crashed', 'OpenTofu failed — see the log, fix the cause, then Retry'],
  'node-failed': ['Node failed', 'crashed', 'A node could not install Kubernetes — see its error below'],
  interrupted: ['Interrupted', 'paused', 'VirtDeck restarted during an operation — Retry to continue'],
  'destroy-failed': ['Destroy failed', 'crashed', 'Retry to finish removing it'],
};
const PHASE_LABEL = { preparing: 'Preparing OS', packages: 'Installing packages', pulling: 'Pulling images', init: 'kubeadm init',
  network: 'Network plugin', storage: 'Storage class', waiting: 'Waiting for API', joining: 'Joining', ready: 'Bootstrapped', failed: 'Failed' };
const k8sBadge = (st) => { const [l, cls] = K8S_STATE[st] || [st, '']; return `<span class="badge ${cls} raw">${esc(l)}</span>`; };
const k8sBusy = (st) => ['creating', 'updating', 'destroying', 'provisioned', 'bootstrapping'].includes(st);

async function viewK8s(first) {
  const name = current.params[0];
  if (name) return viewK8sCluster(name, first);
  const info = await GET('/api/k8s');
  S.k8s = info;
  S.k8sCount = info.clusters.length;
  renderNav();
  if (first) {
    $('#view').innerHTML = `<div class="page-head"><div><h1>Kubernetes</h1><div class="sub">Complete kubeadm clusters on libvirt, built with OpenTofu</div></div><div class="spacer"></div>
      <button class="btn primary" id="k8s-new" ${info.tofu ? '' : 'disabled title="Install OpenTofu first"'}>${icon('plus')} New cluster</button></div>
      <div id="k8s-tofu"></div><div class="card" id="live"></div>`;
    $('#k8s-new').onclick = () => k8sCreate(info);
  }
  $('#k8s-tofu').innerHTML = info.tofu ? '' : `<div class="callout warn">${icon('warn', 18)}<div><b>OpenTofu is not installed.</b> VirtDeck runs <span class="mono">tofu</span> to create clusters.
      From the VirtDeck source folder run <span class="mono">sudo ./install.sh --with-k8s</span>: it installs OpenTofu and ssh-keygen and keeps your settings.
      ${info.ssh_keygen ? '' : '<br>ssh-keygen is missing too, so clusters will get no generated SSH key (you can still paste your own).'}</div></div>`;
  $('#live').innerHTML = info.clusters.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Cluster</th><th>State</th><th>Nodes</th><th class="hide-sm">API endpoint</th><th class="hide-sm">Network</th><th></th></tr></thead><tbody>
    ${info.clusters.map((c) => `<tr data-k8s="${esc(c.name)}"><td><div class="name-cell"><div class="ico-box">${icon('cluster', 15)}</div><div><div class="n">${esc(c.name)}</div>
        <div class="s">Kubernetes ${esc(c.kubernetes)} · ${esc(c.cni)}</div></div></div></td>
      <td>${k8sBadge(c.state)}${c.running ? ' <span class="spinner"></span>' : ''}</td>
      <td>${c.control_planes} control plane${c.control_planes > 1 ? 's' : ''} · ${c.workers} worker${c.workers === 1 ? '' : 's'}</td>
      <td class="mono hide-sm">${esc(c.endpoint)}:6443</td>
      <td class="hide-sm">${c.network.mode === 'nat' ? `NAT <span class="mono">${esc(c.network.cidr)}</span>` : `bridge <span class="mono">${esc(c.network.name)}</span>`}</td>
      <td class="actions"><a class="btn sm" href="#/k8s/${enc(c.name)}">Open</a></td></tr>`).join('')}
    </tbody></table></div>` : `<div class="empty">${icon('cluster', 34)}<h3>No clusters yet</h3>
      <div>A cluster is a set of machines with kubeadm, containerd and a network plugin, ready for <span class="mono">kubectl</span>.</div></div>`;
  $$('#live tr[data-k8s]').forEach((tr) => (tr.onclick = (e) => { if (!e.target.closest('a')) location.hash = `#/k8s/${enc(tr.dataset.k8s)}`; }));
}

async function k8sCreate(info) {
  let pools = [];
  try { pools = (await GET('/api/pools')).filter((p) => p.active); } catch { /* */ }
  const opt = (v, l, sel) => `<option value="${esc(v)}" ${sel ? 'selected' : ''}>${l}</option>`;
  const size = (role, d) => `<div class="row3">
      <div class="field"><label>vCPUs</label><input class="input" type="number" name="${role}_vcpus" min="${role === 'cp' ? 2 : 1}" max="64" value="${d[0]}"></div>
      <div class="field"><label>Memory (MiB)</label><input class="input" type="number" name="${role}_mem" min="${role === 'cp' ? 2048 : 1024}" step="512" value="${d[1]}"></div>
      <div class="field"><label>Disk (GiB)</label><input class="input" type="number" name="${role}_disk" min="10" value="${d[2]}"></div></div>`;
  const r = await modal({
    title: 'New Kubernetes cluster', submit: 'Create cluster', wide: true,
    body: `
      <div class="row2">
        <div class="field"><label>Name</label><input class="input" name="name" placeholder="lab" required pattern="[a-z][a-z0-9-]{0,18}[a-z0-9]" maxlength="20">
          <div class="help">Machines are named <span class="mono">&lt;name&gt;-cp1</span>, <span class="mono">&lt;name&gt;-w1</span>…</div></div>
        <div class="field"><label>Kubernetes</label><select class="input" name="kubernetes">${info.versions.map((v) => opt(v, `v${v}`, v === info.default_version)).join('')}</select></div>
      </div>
      <div class="row2">
        <div class="field"><label>Control planes</label><div class="choice">
          <label><input type="radio" name="control_planes" value="1" checked><b>1</b><span>simple</span></label>
          <label><input type="radio" name="control_planes" value="3"><b>3 (HA)</b><span>floating API address via kube-vip ${esc(info.addons.kube_vip)}</span></label></div></div>
        <div class="field"><label>Workers</label><input class="input" type="number" name="workers" min="0" max="50" value="2">
          <div class="help">0 = workloads run on the control plane. You can add or remove workers later.</div></div>
      </div>
      <details class="adv" open><summary>Machine sizes</summary>
        <div class="sub-label">Control plane</div>${size('cp', [2, 4096, 30])}
        <div class="sub-label" data-wsize>Worker</div><div data-wsize>${size('w', [2, 4096, 40])}</div>
      </details>
      <div class="field"><label>Network</label><div class="choice">
        <label><input type="radio" name="net_mode" value="nat" checked><b>New NAT network</b><span>private subnet; reachable from this host</span></label>
        <label><input type="radio" name="net_mode" value="bridge" ${info.bridges.length ? '' : 'disabled'}><b>Host bridge</b><span>${info.bridges.length ? 'nodes get addresses on your LAN' : 'no host bridges — create one under Host network'}</span></label></div></div>
      <div data-net="nat"><div class="field"><label>Subnet</label><input class="input mono" name="cidr" value="${esc(info.suggested_cidr)}">
        <div class="help">Gateway .1 · API address .5 (HA) · control planes .11+ · workers .21+. Must not overlap ${esc(info.pod_cidr)} (pods) or ${esc(info.service_cidr)} (services).</div></div></div>
      <div data-net="bridge" hidden>
        <div class="row2"><div class="field"><label>Bridge</label><select class="input" name="bridge">${info.bridges.map((b) => opt(b.name, `${esc(b.name)}${b.addresses.length ? ` · ${esc(b.addresses[0])}` : ''}`)).join('')}</select></div>
          <div class="field"><label>First address</label><input class="input mono" name="first_ip" placeholder="192.168.1.200">
            <div class="help">Used in order: API address (HA), control planes, then workers. Keep them out of your DHCP range.</div></div></div>
        <div class="row3"><div class="field"><label>Prefix length</label><input class="input" type="number" name="prefix" min="8" max="30" value="24"></div>
          <div class="field"><label>Gateway</label><input class="input mono" name="gateway" placeholder="192.168.1.1"></div>
          <div class="field"><label>DNS servers</label><input class="input mono" name="dns" placeholder="same as gateway"></div></div>
      </div>
      <div class="row2">
        <div class="field"><label>Network plugin (CNI)</label><select class="input" name="cni">
          ${opt('calico', `Calico ${esc(info.addons.calico)} — network policies`, true)}${opt('flannel', `Flannel ${esc(info.addons.flannel)} — simple overlay`)}</select></div>
        <div class="field"><label>Storage pool</label><select class="input" name="pool">${pools.map((p) => opt(p.name, `${esc(p.name)} · ${bytes(p.available)} free`, p.name === 'default')).join('') || opt('default', 'default')}</select></div>
      </div>
      <div class="field"><label>Base image</label><select class="input" name="image">${info.images.map((i) => opt(i.id, esc(i.label), true)).join('')}${opt('custom', 'Custom — URL or file on this host')}</select>
        <input class="input mono mt-s" name="image_custom" placeholder="https://… or /var/lib/images/ubuntu.img" hidden>
        <div class="help">Downloaded once (≈600 MB) and cached. Custom images must be Ubuntu-compatible (apt, cloud-init, qcow2).</div></div>
      <label class="check"><input type="checkbox" name="local_path" checked> Default storage class <span class="faint">— local-path provisioner ${esc(info.addons.local_path)}, volumes on the node's disk</span></label>
      <label class="check"><input type="checkbox" name="autostart" checked> Start the machines when the host boots</label>
      <div class="field"><label>SSH public keys <span class="faint">(optional, one per line)</span></label><textarea class="input mono" name="ssh_keys" rows="2" placeholder="ssh-ed25519 AAAA… you@laptop"></textarea>
        <div class="help">${info.ssh_keygen ? 'VirtDeck also generates a key you can download.' : 'ssh-keygen is not installed, so paste a key to be able to log in over SSH (the console always works).'}</div></div>
      <div class="k8s-sum" data-sum></div>`,
    onMount: (f) => {
      const sync = () => {
        const mode = f.querySelector('input[name=net_mode]:checked').value;
        $$('[data-net]', f).forEach((x) => (x.hidden = x.dataset.net !== mode));
        f.image_custom.hidden = f.image.value !== 'custom';
        const cps = +f.querySelector('input[name=control_planes]:checked').value, w = Math.max(0, +f.workers.value || 0);
        $$('[data-wsize]', f).forEach((x) => (x.hidden = w === 0));
        const cpu = cps * +f.cp_vcpus.value + w * +f.w_vcpus.value, mem = cps * +f.cp_mem.value + w * +f.w_mem.value, disk = cps * +f.cp_disk.value + w * +f.w_disk.value;
        $('[data-sum]', f).innerHTML = `${icon('cluster', 15)} Creates <b>${cps + w} machines</b>: ${cpu} vCPUs · ${(mem / 1024).toFixed(1)} GiB memory · up to ${disk} GiB disk (thin-provisioned)`;
      };
      f.addEventListener('input', sync); f.addEventListener('change', sync); sync();
    },
    onSubmit: (v) => POST('/api/k8s/clusters', {
      name: v.name.trim().toLowerCase(), kubernetes: v.kubernetes, control_planes: +v.control_planes, workers: +v.workers, cni: v.cni,
      local_path: v.local_path, autostart: v.autostart, pool: v.pool, ssh_keys: v.ssh_keys,
      image: v.image === 'custom' ? v.image_custom.trim() : v.image,
      sizes: { controlplane: { vcpus: +v.cp_vcpus, memory_mib: +v.cp_mem, disk_gib: +v.cp_disk }, worker: { vcpus: +v.w_vcpus, memory_mib: +v.w_mem, disk_gib: +v.w_disk } },
      network: v.net_mode === 'nat' ? { mode: 'nat', cidr: v.cidr } : { mode: 'bridge', bridge: v.bridge, first_ip: v.first_ip, prefix: +v.prefix, gateway: v.gateway, dns: v.dns || v.gateway },
    }),
  });
  if (r) { toast(`Creating cluster ${r.name}`, 'ok'); location.hash = `#/k8s/${enc(r.name)}`; }
}

async function viewK8sCluster(name, first) {
  const seq = navSeq;
  const c = await GET(`/api/k8s/clusters/${enc(name)}`);
  if (stale(seq)) return;
  const base = `/api/k8s/clusters/${enc(name)}`;
  if (first) {
    S.k8sLog = { offset: 0 };
    $('#view').innerHTML = `<div class="page-head"><a href="#/k8s" class="btn icon ghost" title="All clusters">${icon('back')}</a>
        <div><h1>${esc(name)}</h1><div class="sub" id="k8s-sub"></div></div><div class="spacer"></div>
        <a class="btn" href="${base}/kubeconfig" download>${icon('file', 14)} kubeconfig</a>
        <button class="btn icon" id="k8s-more" title="More">${icon('more', 16)}</button></div>
      <div id="k8s-state"></div>
      <div class="grid two mt"><div class="card"><div class="card-head"><h3>Cluster</h3></div><div class="card-body"><dl class="kv" id="k8s-kv"></dl></div></div>
        <div class="card"><div class="card-head"><h3>Connect</h3></div><div class="card-body" id="k8s-connect"></div></div></div>
      <div class="card mt"><div class="card-head"><h3>Nodes</h3><div class="spacer"></div><button class="btn sm" id="k8s-scale">${icon('plus', 13)} Workers…</button></div><div id="k8s-nodes"></div></div>
      <div class="card mt"><div class="card-head"><h3>OpenTofu &amp; bootstrap log</h3><div class="spacer"></div>
        <label class="check" style="margin:0"><input type="checkbox" id="k8s-follow" checked> follow</label></div>
        <pre class="logbox" id="k8s-log"></pre></div>`;
    $('#k8s-more').onclick = (e) => menu(e.currentTarget, [
      { label: 'Download SSH key', icon: 'key', disabled: !S.k8sCur?.ssh_key, run: () => (location.href = `${base}/ssh-key`) },
      { label: 'Download OpenTofu project', icon: 'code', run: () => (location.href = `${base}/project.zip`) },
      { label: 'Retry', icon: 'refresh', disabled: !['failed', 'interrupted', 'destroy-failed', 'node-failed'].includes(S.k8sCur?.state) || S.k8sCur?.running,
        run: () => run(() => POST(`${base}/retry`), 'Retrying') },
      '-',
      { label: 'Destroy cluster…', icon: 'trash', danger: true, disabled: S.k8sCur?.running, run: () => k8sDestroy(name) },
      { label: 'Forget (keep machines)…', icon: 'x', danger: true, disabled: S.k8sCur?.running, run: async () => {
        if (await confirmBox('Forget cluster?', `Remove VirtDeck's record of <b>${esc(name)}</b> (state, certificates, keys) but leave its machines, disks and network alone. Use this only if you already removed them yourself.`, 'Forget')) {
          await run(() => api('DELETE', `${base}?forget=1`), 'Forgotten'); location.hash = '#/k8s'; } } },
    ]);
    $('#k8s-scale').onclick = () => k8sScale(S.k8sCur);
  }
  S.k8sCur = c;
  const [label, , hint] = K8S_STATE[c.state] || [c.state, '', ''];
  $('#k8s-sub').innerHTML = `${k8sBadge(c.state)} Kubernetes ${esc(c.api.version || `v${c.kubernetes}`)} · ${esc(c.cni)}`;
  $('#k8s-state').innerHTML = c.state === 'ready' ? '' : `<div class="callout ${['failed', 'node-failed', 'destroy-failed'].includes(c.state) ? 'bad' : k8sBusy(c.state) ? 'info' : 'warn'}">
      ${k8sBusy(c.state) ? '<span class="spinner"></span>' : icon('warn', 18)}<div><b>${esc(label)}</b> — ${esc(c.message || hint)}</div></div>`;
  const net = c.network;
  $('#k8s-kv').innerHTML = `<dt>API endpoint</dt><dd class="mono">https://${esc(c.endpoint)}:6443${c.control_planes > 1 ? ' <span class="faint">(kube-vip)</span>' : ''}</dd>
    <dt>Nodes</dt><dd>${c.api.reachable ? `${c.api.ready}/${c.control_planes + c.workers} Ready` : `${c.control_planes + c.workers} planned`}</dd>
    <dt>Network</dt><dd>${net.mode === 'nat' ? `NAT <span class="mono">${esc(net.cidr)}</span> (libvirt network <span class="mono">${esc(net.name)}</span>)` : `bridge <span class="mono">${esc(net.name)}</span> · ${esc(net.cidr)}`}</dd>
    <dt>Pods / services</dt><dd class="mono">10.244.0.0/16 · 10.96.0.0/12</dd>
    <dt>Sizes</dt><dd>control plane ${c.sizes.controlplane.vcpus} vCPU · ${c.sizes.controlplane.memory_mib} MiB · ${c.sizes.controlplane.disk_gib} GiB${c.workers ? `<br>worker ${c.sizes.worker.vcpus} vCPU · ${c.sizes.worker.memory_mib} MiB · ${c.sizes.worker.disk_gib} GiB` : ''}</dd>
    <dt>Storage class</dt><dd>${c.local_path ? 'local-path (default)' : 'none'}</dd>`;
  const first_ip = c.nodes[0]?.ip || c.endpoint;
  $('#k8s-connect').innerHTML = `<p class="faint" style="margin-top:0">Copy or download the kubeconfig to your computer, then:</p>
    <pre class="code">kubectl --kubeconfig ${esc(name)}.kubeconfig get nodes</pre>
    <button class="btn sm" data-kc-show>${icon('file', 13)} Show kubeconfig</button>
    <p class="faint">Nodes: user <span class="mono">ubuntu</span>${c.ssh_key ? ` — <span class="mono">ssh -i ${esc(name)}-id_ed25519 ubuntu@${esc(first_ip)}</span>` : ''}.
      Console password <span class="mono pw" data-pw>••••••••</span> <button class="btn sm ghost" data-pw-show>show</button></p>
    ${net.mode === 'nat' ? '<p class="faint" style="margin-bottom:0">The NAT network is reachable from this host. From other computers, use a host bridge network instead, or route to it.</p>' : ''}`;
  $('[data-pw-show]').onclick = (e) => { $('[data-pw]').textContent = c.password; e.target.remove(); };
  $('[data-kc-show]').onclick = () => k8sShowKubeconfig(name);
  const phaseHtml = (n) => {
    if (!n.phase) return '<span class="faint">—</span>';
    const p = n.phase;
    return p.phase === 'failed' ? `<span class="badge crashed raw" title="${esc(p.detail)}">failed</span> <button class="btn sm ghost" data-err="${esc(n.name)}">why?</button>`
      : `<span class="badge ${p.phase === 'ready' ? 'running' : 'accent'} raw">${esc(PHASE_LABEL[p.phase] || p.phase)}</span>`;
  };
  $('#k8s-nodes').innerHTML = `<div class="table-wrap"><table class="t"><thead><tr><th>Node</th><th>Role</th><th>Address</th><th>Machine</th><th>Bootstrap</th><th>Kubernetes</th></tr></thead><tbody>
    ${c.nodes.map((n) => `<tr><td><div class="name-cell"><div class="ico-box">${icon(n.role === 'controlplane' ? 'cluster' : 'vm', 15)}</div><div>
        <div class="n">${n.vm.exists ? `<a href="#/machines/${enc(n.vm.uuid)}">${esc(n.name)}</a>` : esc(n.name)}</div><div class="s">${n.vcpus} vCPU · ${n.memory_mib} MiB</div></div></div></td>
      <td>${n.role === 'controlplane' ? 'control plane' : 'worker'}</td><td class="mono">${esc(n.ip)}</td>
      <td>${n.vm.exists ? `<span class="dot ${n.vm.active ? 'running' : ''}" style="display:inline-block;margin-right:6px"></span>${n.vm.active ? 'running' : 'stopped'}` : '<span class="faint">not created</span>'}</td>
      <td>${phaseHtml(n)}</td>
      <td>${n.k8s ? `<span class="badge ${n.k8s.ready ? 'running' : 'paused'} raw">${n.k8s.ready ? 'Ready' : 'NotReady'}</span> <span class="faint mono">${esc(n.k8s.version || '')}</span>` : '<span class="faint">not joined</span>'}</td></tr>`).join('')}
    </tbody></table></div>`;
  $$('[data-err]').forEach((b) => (b.onclick = () => {
    const n = c.nodes.find((x) => x.name === b.dataset.err);
    modal({ title: `${n.name} failed`, submit: null, cancel: 'Close', wide: true,
      body: `<p>The bootstrap script stopped on this node. The full log is <span class="mono">/var/log/virtdeck-k8s.log</span> on the node (open its console).</p><pre class="logbox">${esc(n.phase.detail)}</pre>` });
  }));
  $('#k8s-scale').disabled = c.running || ['creating', 'destroying', 'failed'].includes(c.state);
  // log: append only what's new
  try {
    const lg = await GET(`${base}/log?offset=${S.k8sLog.offset}`);
    if (stale(seq)) return;
    const box = $('#k8s-log');
    if (lg.offset < S.k8sLog.offset || !S.k8sLog.offset) box.textContent = '';
    if (lg.text) box.textContent += lg.text;
    S.k8sLog.offset = lg.offset;
    if ($('#k8s-follow').checked) box.scrollTop = box.scrollHeight;
  } catch { /* log is optional */ }
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* insecure context or denied */ }
  const ta = document.createElement('textarea');
  ta.value = text; ta.style.cssText = 'position:fixed;opacity:0';
  document.body.appendChild(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { /* */ }
  ta.remove();
  return ok;
}

async function k8sShowKubeconfig(name) {
  let text;
  try {
    const r = await fetch(`/api/k8s/clusters/${enc(name)}/kubeconfig`, { credentials: 'same-origin' });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
    text = await r.text();
  } catch (e) { return toast(e.message, 'bad'); }
  modal({
    title: `kubeconfig · ${name}`, submit: null, cancel: 'Close', wide: true,
    body: `<p class="faint" style="margin-top:0">Cluster-admin access: keep it private. On the client, save it as <span class="mono">~/.kube/config</span>
        (or any file and point <span class="mono">KUBECONFIG</span> at it).</p>
      <div class="kc-actions"><button type="button" class="btn primary sm" data-kc-copy>${icon('file', 13)} Copy</button>
        <a class="btn sm" href="/api/k8s/clusters/${enc(name)}/kubeconfig" download>Download ${esc(name)}.kubeconfig</a></div>
      <textarea class="input mono kc-text" readonly rows="14" spellcheck="false">${esc(text)}</textarea>
      <div class="sub-label">On the client (Linux / macOS)</div>
      <pre class="code">mkdir -p ~/.kube && nano ~/.kube/${esc(name)}.kubeconfig     # paste, save
chmod 600 ~/.kube/${esc(name)}.kubeconfig
export KUBECONFIG=~/.kube/${esc(name)}.kubeconfig
kubectl get nodes</pre>`,
    onMount: (f) => {
      const ta = $('.kc-text', f);
      ta.onfocus = () => ta.select();
      const btn = $('[data-kc-copy]', f);
      btn.onclick = async () => {
        const ok = await copyText(text);
        if (ok) { btn.textContent = 'Copied ✓'; toast('kubeconfig copied to the clipboard', 'ok'); }
        else { ta.focus(); ta.select(); toast('Press Ctrl+C to copy the selected text', ''); }
      };
    },
  });
}

async function k8sScale(c) {
  const r = await modal({
    title: `Workers · ${c.name}`, submit: 'Apply',
    body: `<div class="field"><label>Number of workers</label><input class="input" type="number" name="workers" min="0" max="50" value="${c.workers}">
      <div class="help">Adding creates <span class="mono">${esc(c.name)}-w${c.workers + 1}</span>… which join automatically.
      Removing deletes the highest-numbered workers: VirtDeck removes them from Kubernetes first (their pods move to other nodes), then deletes the machines and disks.</div></div>`,
    onSubmit: (v) => POST(`/api/k8s/clusters/${enc(c.name)}/scale`, { workers: +v.workers }),
  });
  if (r) { toast('Scaling…', 'ok'); navigate(); }
}

async function k8sDestroy(name) {
  if (!(await confirmBox('Destroy cluster?', `This deletes every machine of <b>${esc(name)}</b>, their disks${S.k8sCur?.network.mode === 'nat' ? ', its NAT network' : ''} and the cluster's certificates. Workloads and data in it are lost.`, 'Destroy'))) return;
  await run(() => api('DELETE', `/api/k8s/clusters/${enc(name)}`), 'Destroying cluster');
  navigate();
}

async function viewNetworks(first) {
  S.networks = await GET('/api/networks');
  renderNav();
  if (first) {
    $('#view').innerHTML = `<div class="page-head"><div><h1>Networks</h1><div class="sub">libvirt virtual networks</div></div><div class="spacer"></div>
      <button class="btn primary" id="net-new">${icon('plus')} New network</button></div><div class="card" id="live"></div>`;
    $('#net-new').onclick = createNetwork;
  }
  $('#live').innerHTML = S.networks.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Name</th><th>State</th><th>Mode</th><th>Bridge</th><th class="hide-sm">Address</th><th class="hide-sm">DHCP range</th><th></th></tr></thead><tbody>
    ${S.networks.map((n) => `<tr><td><div class="name-cell"><div class="ico-box">${icon('net', 15)}</div><div><div class="n">${esc(n.name)}</div><div class="s">${n.autostart ? 'autostart' : 'manual start'}</div></div></div></td>
      <td><span class="badge ${n.active ? 'active' : ''}">${n.active ? 'active' : 'inactive'}</span></td>
      <td><span class="badge accent raw">${esc(n.mode)}</span></td><td class="mono">${esc(n.bridge || '—')}</td>
      <td class="mono hide-sm">${n.address ? `${esc(n.address)}/${esc(n.netmask)}` : '—'}</td><td class="mono hide-sm">${esc(n.dhcp || '—')}</td>
      <td class="actions"><button class="btn sm" data-ls="${esc(n.name)}" ${n.active && n.address ? '' : 'disabled'}>Leases</button> <button class="btn sm icon ghost" data-nm="${esc(n.name)}">${icon('more', 15)}</button></td></tr>`).join('')}
    </tbody></table></div>` : `<div class="empty">${icon('net', 34)}<h3>No networks</h3><div>Create a NAT network so guests can reach the internet.</div></div>`;
  $$('[data-nm]').forEach((b) => (b.onclick = () => {
    const n = S.networks.find((x) => x.name === b.dataset.nm);
    const A = (a, msg) => () => run(() => POST(`/api/networks/${enc(n.name)}/action/${a}`), msg);
    menu(b, [
      n.active ? { label: 'Stop', icon: 'stop', run: A('stop', 'Network stopped') } : { label: 'Start', icon: 'play', run: A('start', 'Network started') },
      { label: n.autostart ? 'Disable autostart' : 'Enable autostart', icon: 'bolt', run: A(n.autostart ? 'autostart-off' : 'autostart-on', 'Autostart updated') },
      '-',
      { label: 'Delete…', icon: 'trash', danger: true, run: async () => { if (await confirmBox('Delete network?', `Delete network <b>${esc(n.name)}</b>? Machines using it will lose connectivity.`, 'Delete')) A('delete', 'Network deleted')(); } },
    ]);
  }));
  $$('[data-ls]').forEach((b) => (b.onclick = async () => {
    const leases = await GET(`/api/networks/${enc(b.dataset.ls)}/leases`);
    modal({ title: `DHCP leases · ${b.dataset.ls}`, submit: null, cancel: 'Close', wide: true,
      body: leases.length ? `<table class="t"><thead><tr><th>Hostname</th><th>IP</th><th>MAC</th><th>Expires</th></tr></thead><tbody>
        ${leases.map((l) => `<tr><td>${esc(l.hostname || '—')}</td><td class="mono">${esc(l.ip)}</td><td class="mono">${esc(l.mac)}</td><td>${l.expires ? new Date(l.expires * 1000).toLocaleString() : '—'}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty" style="padding:24px">No active leases.</div>' });
  }));
}

async function createNetwork() {
  const r = await modal({
    title: 'New network', submit: 'Create network',
    body: `<div class="field"><label>Name</label><input class="input" name="name" placeholder="lab" required></div>
      <div class="field"><label>Mode</label><div class="choice">
        <label><input type="radio" name="mode" value="nat" checked><b>NAT</b><span>Private subnet with internet</span></label>
        <label><input type="radio" name="mode" value="isolated"><b>Isolated</b><span>Guests + host only</span></label>
        <label><input type="radio" name="mode" value="route"><b>Routed</b><span>No NAT, needs routes</span></label>
        <label><input type="radio" name="mode" value="bridge"><b>Bridge</b><span>Existing host bridge</span></label>
      </div></div>
      <div class="field" id="f-cidr"><label>Subnet (CIDR)</label><input class="input" name="cidr" value="192.168.${100 + Math.floor(Math.random() * 100)}.0/24"><div class="help">First host is the gateway; DHCP serves the rest.</div></div>
      <div class="field" id="f-br" hidden><label>Host bridge</label><input class="input" name="bridge" placeholder="br0" list="hb-list"><datalist id="hb-list"></datalist><div class="help">Create bridges on the <a href="#/hostnet" data-x>Host network</a> page.</div></div>`,
    onMount: (f) => {
      $$('input[name=mode]', f).forEach((r2) => (r2.onchange = () => { const b = f.mode.value === 'bridge'; $('#f-cidr', f).hidden = b; $('#f-br', f).hidden = !b; }));
      GET('/api/hostnet/bridges').then((bs) => { $('#hb-list', f).innerHTML = bs.map((b) => `<option value="${esc(b)}">`).join(''); }).catch(() => {});
    },
    onSubmit: (v) => POST('/api/networks', v),
  });
  if (r) { toast('Network created', 'ok'); refresh(); }
}

/* ----------------------------------------------------------- host network */
const BOND_MODES = [
  ['802.3ad', 'LACP (802.3ad)', 'Aggregates links; switch ports must be in an LACP group'],
  ['active-backup', 'Active-backup', 'Failover only; works with any switch'],
  ['balance-alb', 'Adaptive load balancing', 'TX+RX balancing, no switch config'],
  ['balance-tlb', 'Transmit load balancing', 'TX balancing, no switch config'],
  ['balance-xor', 'Balance XOR', 'Static aggregation (switch EtherChannel, no LACP)'],
  ['balance-rr', 'Round-robin', 'Static aggregation; may reorder packets'],
  ['broadcast', 'Broadcast', 'Send on all links (special cases)'],
];
const KIND_ICON = { bridge: 'bridge', bond: 'bond', vlan: 'vlan', ethernet: 'port', veth: 'port', dummy: 'port', wireless: 'net' };
const clone = (o) => JSON.parse(JSON.stringify(o));
const canon = (o) => (Array.isArray(o) ? `[${o.map(canon).join(',')}]` : o && typeof o === 'object'
  ? `{${Object.keys(o).sort().map((k) => `${JSON.stringify(k)}:${canon(o[k])}`).join(',')}}` : JSON.stringify(o));
const cfgKey = (c) => canon([...(c?.interfaces || [])].sort((a, b) => a.name.localeCompare(b.name)));

function hnSummary(it) {
  const parts = [];
  if (it.type === 'bond') parts.push(`${(BOND_MODES.find((m) => m[0] === it.mode) || [0, it.mode])[1]} · ${it.members.join(' + ')}${it.lacp_rate ? ` · LACP ${it.lacp_rate}` : ''}${it.xmit_hash_policy ? ` · ${it.xmit_hash_policy}` : ''}`);
  if (it.type === 'bridge') parts.push(`ports: ${it.members.length ? it.members.join(', ') : 'none'}${it.stp ? ' · STP' : ''}${it.vlan_filtering ? ' · VLAN-aware' : ''}`);
  if (it.type === 'vlan') parts.push(`VLAN ${it.vlan_id} on ${it.parent}`);
  const v4 = it.ipv4 || { method: 'none' };
  if (v4.method === 'dhcp') parts.push('IPv4 DHCP');
  if (v4.method === 'static') parts.push(`${(v4.addresses || []).join(', ')}${v4.gateway ? ` via ${v4.gateway}` : ''}`);
  const v6 = it.ipv6 || { method: 'none' };
  if (v6.method === 'auto') parts.push('IPv6 SLAAC');
  if (v6.method === 'static') parts.push((v6.addresses || []).join(', '));
  if (it.mtu) parts.push(`MTU ${it.mtu}`);
  return parts.join(' · ');
}

function hnDiff() {
  const base = Object.fromEntries((S.hn?.committed?.interfaces || []).map((i) => [i.name, i]));
  const now = Object.fromEntries((S.draft?.interfaces || []).map((i) => [i.name, i]));
  const d = {};
  for (const n of Object.keys(now)) d[n] = !base[n] ? 'new' : canon(base[n]) !== canon(now[n]) ? 'changed' : '';
  for (const n of Object.keys(base)) if (!now[n]) d[n] = 'removed';
  return d;
}

async function viewHostNet(first) {
  const hn = await GET('/api/hostnet');
  S.hn = hn;
  hn.committed ||= { interfaces: [] };
  const serverCfg = hn.pending ? hn.pending.config : hn.committed;
  S.hnServer = serverCfg;
  // The draft follows the server until the user edits it.
  const dirty = S.draft && cfgKey(S.draft) !== S.draftBase;
  if (!S.draft || !dirty) { S.draft = clone(serverCfg); S.draftBase = cfgKey(serverCfg); }
  if (first) {
    $('#view').innerHTML = `<div class="page-head"><div><h1>Host network</h1><div class="sub">Bridges, bonds (LACP), VLANs and IP settings on this host</div></div><div class="spacer"></div>
      <button class="btn" id="hn-export">${icon('code', 15)} Export</button>
      <button class="btn primary" id="hn-add">${icon('plus')} Add</button></div><div id="live"></div>`;
    $('#hn-add').onclick = (e) => menu(e.currentTarget, [
      { label: 'Bridge', icon: 'bridge', run: () => hnEdit({ type: 'bridge' }) },
      { label: 'Bond / LACP', icon: 'bond', run: () => hnEdit({ type: 'bond' }) },
      { label: 'VLAN', icon: 'vlan', run: () => hnEdit({ type: 'vlan' }) },
    ]);
    $('#hn-export').onclick = hnExport;
  }
  drawHostNet();
}

function drawHostNet() {
  const hn = S.hn, live = $('#live');
  if (!live || !hn) return;
  const diff = hnDiff();
  const changes = Object.entries(diff).filter(([, v]) => v);
  const managed = new Set((S.draft?.interfaces || []).map((i) => i.name));
  const memberOf = {};
  (S.draft?.interfaces || []).forEach((i) => (i.members || []).forEach((m) => (memberOf[m] = i.name)));
  const disabled = !hn.available;
  let html = '';
  if (!hn.available) {
    html += `<div class="banner warn">${icon('warn', 18)}<div><b>Read-only.</b> The network helper isn't running, so changes can't be applied. <span class="muted">${esc(hn.reason || '')}</span><div class="faint" style="font-size:12px">It starts with the VirtDeck service when launched as root (the default install).</div></div></div>`;
  }
  if (hn.pending) {
    html += `<div class="banner pending">${icon('restore', 20)}<div style="flex:1"><b>Network change applied — keep it?</b><div class="muted">If you don't confirm, it is rolled back automatically in <b id="hn-count" class="mono">${hn.pending.remaining}s</b>. Being able to click here proves you still have access.</div></div>
      <button class="btn" id="hn-rb">Roll back now</button><button class="btn primary" id="hn-keep">${icon('check', 15)} Keep changes</button></div>`;
  }
  if (changes.length && !hn.pending) {
    html += `<div class="banner draft">${icon('cog', 18)}<div style="flex:1"><b>${changes.length} unsaved change${changes.length > 1 ? 's' : ''}</b> <span class="muted">${changes.map(([n, v]) => `${esc(n)} (${v})`).join(', ')}</span></div>
      <button class="btn" id="hn-discard">Discard</button><button class="btn primary" id="hn-review" ${disabled ? 'disabled' : ''}>Review &amp; apply…</button></div>`;
  }
  if (hn.last_event && !hn.pending) html += `<div class="faint" style="font-size:12px;margin:-6px 0 12px">Last change: ${esc(hn.last_event)}</div>`;

  // Managed configuration
  const removed = Object.entries(diff).filter(([, v]) => v === 'removed').map(([n]) => (hn.committed.interfaces.find((i) => i.name === n)));
  const rows = [...(S.draft?.interfaces || []), ...removed];
  html += `<div class="card"><div class="card-head"><h3>Managed by VirtDeck</h3><span class="faint" style="font-size:12px">applied live, re-applied at boot</span></div>
    ${rows.length ? `<div class="card-body" style="padding-top:2px;padding-bottom:2px"><div class="list">${rows.map((it) => {
      const st = diff[it.name];
      return `<div class="list-item" style="${st === 'removed' ? 'opacity:.55;text-decoration:line-through' : ''}">
        <div class="ico-box">${icon(KIND_ICON[it.type] || 'port', 16)}</div>
        <div class="grow"><div class="t1">${esc(it.name)} <span class="badge">${it.type === 'bond' && it.mode === '802.3ad' ? 'bond · LACP' : esc(it.type)}</span> ${st ? `<span class="badge ${st === 'new' ? 'running' : st === 'removed' ? 'crashed' : 'paused'}">${st}</span>` : ''}</div>
          <div class="t2" style="font-family:var(--font);font-size:12.5px">${esc(hnSummary(it)) || '<span class="faint">no addressing</span>'}</div></div>
        ${st === 'removed' ? `<button class="btn sm" data-undo="${esc(it.name)}">Undo</button>` : `<button class="btn sm" data-edit="${esc(it.name)}">Edit</button><button class="btn sm icon danger" data-rm="${esc(it.name)}">${icon('trash', 14)}</button>`}
      </div>`;
    }).join('')}</div></div>`
    : `<div class="empty" style="padding:34px">${icon('bridge', 34)}<h3>Nothing managed yet</h3><div style="max-width:520px;margin:0 auto">Create a <b>bridge</b> to put VMs directly on your LAN, a <b>bond</b> to combine NICs with LACP or failover, or <b>VLANs</b> to split traffic. You can also use “Bridge it” on a NIC below.</div></div>`}</div>`;

  // Live interfaces (tree)
  const links = hn.links.filter((l) => l.kind !== 'loopback');
  const byMaster = {};
  links.forEach((l) => { if (l.master) (byMaster[l.master] ||= []).push(l); });
  const top = links.filter((l) => !l.master || !links.find((x) => x.name === l.master));
  const order = (a, b) => (a.protected - b.protected) || a.name.localeCompare(b.name);
  const row = (l, depth) => {
    const owner = l.libvirt_network ? `<span class="badge accent raw">libvirt: ${esc(l.libvirt_network)}</span>`
      : managed.has(l.name) ? '<span class="badge running">VirtDeck</span>'
      : l.name.startsWith('vnet') ? '<span class="badge">VM port</span>'
      : l.protected ? '<span class="badge">system</span>' : '';
    const canAct = !l.protected && !managed.has(l.name) && !memberOf[l.name] && ['ethernet', 'veth', 'dummy'].includes(l.kind);
    return `<tr>
      <td><div class="name-cell" style="padding-left:${depth * 26}px">${depth ? '<span class="faint">└</span>' : ''}<div class="ico-box" style="${l.carrier ? 'color:var(--green)' : ''}">${icon(KIND_ICON[l.kind] || 'port', 15)}</div>
        <div><div class="n">${esc(l.name)}</div><div class="s">${esc(l.kind)}${l.vlan ? ` ${l.vlan.id}` : ''}${l.bond ? ` · ${esc(l.bond.mode)}` : ''}${l.driver ? ` · ${esc(l.driver)}` : ''}</div></div></div></td>
      <td><span class="dot ${l.carrier ? 'running' : l.up ? 'paused' : ''}" style="display:inline-block;margin-right:7px"></span>${l.carrier ? (l.speed ? `${l.speed >= 1000 ? l.speed / 1000 + ' Gb/s' : l.speed + ' Mb/s'}` : 'up') : l.up ? 'no carrier' : 'down'}</td>
      <td class="mono hide-sm" style="font-size:12px">${esc(l.mac || '')}</td>
      <td class="num hide-sm">${l.mtu}</td>
      <td>${l.addresses.filter((a) => !a.address.startsWith('fe80')).map((a) => `<span class="ip" title="${a.dynamic ? 'dynamic' : 'static'}">${esc(a.address)}</span>`).join('') || '<span class="faint">—</span>'}</td>
      <td class="hide-sm">${owner}${memberOf[l.name] && !l.master ? ` <span class="badge paused raw">→ ${esc(memberOf[l.name])}</span>` : ''}</td>
      <td class="actions">${canAct && !disabled ? `<button class="btn sm" data-bridgeit="${esc(l.name)}">${icon('bridge', 14)} Bridge it</button> <button class="btn sm ghost" data-cfg="${esc(l.name)}">Configure</button>` : ''}</td></tr>
      ${(byMaster[l.name] || []).sort(order).map((c) => row(c, depth + 1)).join('')}`;
  };
  const dflt = hn.routes.filter((r) => r.gateway).map((r) => `${esc(r.gateway)} via ${esc(r.dev)}`).join(' · ');
  html += `<div class="card mt"><div class="card-head"><h3>Interfaces on this host</h3><div class="spacer"></div><span class="faint" style="font-size:12px">${dflt ? `default route: ${dflt}` : 'no default route'}</span></div>
    <div class="table-wrap"><table class="t"><thead><tr><th>Interface</th><th>Link</th><th class="hide-sm">MAC</th><th class="hide-sm">MTU</th><th>Addresses</th><th class="hide-sm">Owner</th><th></th></tr></thead>
    <tbody>${top.sort(order).map((l) => row(l, 0)).join('')}</tbody></table></div></div>
    <p class="faint" style="font-size:12px;margin-top:10px">Interfaces created by libvirt (virbr*, vnet*) and loopback are read-only here. Manage libvirt's own NAT networks on the Virtual networks page.</p>`;
  live.innerHTML = html;

  $('#hn-keep') && ($('#hn-keep').onclick = () => run(() => POST('/api/hostnet/confirm'), 'Network configuration saved'));
  $('#hn-rb') && ($('#hn-rb').onclick = () => run(() => POST('/api/hostnet/rollback'), 'Rolled back'));
  $('#hn-discard') && ($('#hn-discard').onclick = () => { S.draft = clone(S.hnServer); S.draftBase = cfgKey(S.draft); drawHostNet(); });
  $('#hn-review') && ($('#hn-review').onclick = hnReview);
  $$('[data-edit]', live).forEach((b) => (b.onclick = () => hnEdit(clone(S.draft.interfaces.find((i) => i.name === b.dataset.edit)), true)));
  $$('[data-rm]', live).forEach((b) => (b.onclick = () => { S.draft.interfaces = S.draft.interfaces.filter((i) => i.name !== b.dataset.rm); drawHostNet(); }));
  $$('[data-undo]', live).forEach((b) => (b.onclick = () => { S.draft.interfaces.push(clone(hn.committed.interfaces.find((i) => i.name === b.dataset.undo))); drawHostNet(); }));
  $$('[data-bridgeit]', live).forEach((b) => (b.onclick = () => hnEdit({ type: 'bridge', name: nextName('br'), members: [b.dataset.bridgeit] })));
  $$('[data-cfg]', live).forEach((b) => (b.onclick = () => {
    const l = hn.links.find((x) => x.name === b.dataset.cfg);
    const v4 = l.addresses.filter((a) => a.family === 'inet');
    hnEdit({ type: 'ethernet', name: l.name, ipv4: v4.length ? (v4.some((a) => a.dynamic) ? { method: 'dhcp' } : { method: 'static', addresses: v4.map((a) => a.address), gateway: gwFor(l.name) }) : { method: 'none' } });
  }));
  // countdown
  clearInterval(S.hnTick);
  if (hn.pending) {
    const end = Date.now() + hn.pending.remaining * 1000;
    S.hnTick = setInterval(() => {
      const el = $('#hn-count');
      if (!el) return clearInterval(S.hnTick);
      el.textContent = `${Math.max(0, Math.round((end - Date.now()) / 1000))}s`;
    }, 500);
  }
}

function nextName(prefix) {
  const used = new Set([...S.hn.links.map((l) => l.name), ...S.draft.interfaces.map((i) => i.name)]);
  for (let i = 0; ; i++) if (!used.has(`${prefix}${i}`)) return `${prefix}${i}`;
}
const gwFor = (dev) => (S.hn.routes.find((r) => r.dev === dev && r.family === 'inet' && r.gateway) || {}).gateway || '';

function memberCandidates(type, self) {
  const draft = S.draft.interfaces;
  const owner = {};
  draft.forEach((i) => (i.members || []).forEach((m) => (owner[m] = i.name)));
  const draftNames = new Set(draft.map((i) => i.name));
  const out = [];
  for (const l of S.hn.links) {
    if (l.protected || l.name === self) continue;
    const leaf = ['ethernet', 'veth', 'dummy'].includes(l.kind);
    const ok = type === 'bond' ? leaf : leaf || ['bond', 'vlan'].includes(l.kind);
    if (!ok) continue;
    if (l.master && !owner[l.name] && !draftNames.has(l.master)) out.push({ name: l.name, l, taken: `member of ${l.master}` });
    else out.push({ name: l.name, l, taken: owner[l.name] && owner[l.name] !== self ? `in ${owner[l.name]}` : '' });
  }
  if (type === 'bridge') {
    draft.filter((i) => (i.type === 'bond' || i.type === 'vlan') && i.name !== self && !S.hn.links.find((l) => l.name === i.name))
      .forEach((i) => out.push({ name: i.name, l: { kind: i.type, addresses: [] }, pending: true, taken: owner[i.name] && owner[i.name] !== self ? `in ${owner[i.name]}` : '' }));
  }
  return out;
}

function ipBlock(fam, v) {
  const m = v?.method || 'none';
  const opts = fam === 4 ? [['none', 'None'], ['dhcp', 'DHCP'], ['static', 'Static']] : [['none', 'None'], ['auto', 'Auto (SLAAC)'], ['static', 'Static']];
  return `<div class="field"><label>IPv${fam}</label><div class="choice compact">${opts.map(([k, l]) => `<label><input type="radio" name="m${fam}" value="${k}" ${m === k ? 'checked' : ''}><b>${l}</b></label>`).join('')}</div></div>
    <div class="row2" data-static="${fam}" ${m === 'static' ? '' : 'hidden'}>
      <div class="field"><label>Addresses (CIDR, one per line)</label><textarea class="input mono" rows="2" name="a${fam}" placeholder="${fam === 4 ? '192.168.1.10/24' : '2001:db8::10/64'}">${esc((v?.addresses || []).join('\n'))}</textarea></div>
      <div class="field"><label>Gateway</label><input class="input mono" name="g${fam}" value="${esc(v?.gateway || '')}" placeholder="${fam === 4 ? '192.168.1.1' : 'fe80::1'}"><div class="help">Only one interface may hold the default gateway.</div></div>
    </div>`;
}

async function hnEdit(it, editing = false) {
  if (!S.hn?.available) return toast('Network helper not running — read-only', 'bad');
  const t = it.type;
  it = { members: [], ipv4: { method: 'none' }, ipv6: { method: 'none' }, ...it };
  if (!it.name) it.name = t === 'bridge' ? nextName('br') : t === 'bond' ? nextName('bond') : '';
  const cands = t === 'bond' || t === 'bridge' ? memberCandidates(t, it.name) : [];
  const parents = t === 'vlan' ? [
    ...S.draft.interfaces.filter((i) => ['bridge', 'bond', 'ethernet'].includes(i.type)).map((i) => i.name),
    ...S.hn.links.filter((l) => !l.protected && ['ethernet', 'bond', 'bridge', 'veth', 'dummy'].includes(l.kind)).map((l) => l.name),
  ].filter((v, i, a) => a.indexOf(v) === i) : [];
  const memberList = cands.length ? `<div class="member-list">${cands.map((c) => {
    const addr = (c.l.addresses || []).filter((a) => a.family === 'inet').map((a) => a.address).join(', ');
    return `<label class="member ${c.taken ? 'off' : ''}"><input type="checkbox" name="mem" value="${esc(c.name)}" ${it.members.includes(c.name) ? 'checked' : ''} ${c.taken && !it.members.includes(c.name) ? 'disabled' : ''}>
      <span class="ico-box" style="width:28px;height:28px;${c.l.carrier ? 'color:var(--green)' : ''}">${icon(KIND_ICON[c.l.kind] || 'port', 14)}</span>
      <span class="grow"><b>${esc(c.name)}</b> <span class="faint">${esc(c.l.kind)}${c.pending ? ' · pending' : ''}${c.l.speed ? ` · ${c.l.speed >= 1000 ? c.l.speed / 1000 + 'G' : c.l.speed + 'M'}` : ''}${c.l.carrier === false ? ' · no link' : ''}</span>
        ${addr ? `<span class="ip" style="margin-left:6px">${esc(addr)}</span>` : ''}</span>
      ${c.taken ? `<span class="faint" style="font-size:12px">${esc(c.taken)}</span>` : ''}</label>`;
  }).join('')}</div>` : '<div class="faint">No eligible interfaces.</div>';

  const body = `
    <div class="row2">
      <div class="field"><label>Name</label><input class="input mono" name="name" value="${esc(it.name)}" ${editing || t === 'ethernet' ? 'readonly' : ''} required maxlength="15"></div>
      <div class="field"><label>MTU</label><input class="input" type="number" name="mtu" value="${esc(it.mtu || '')}" placeholder="default (1500)" min="576" max="9216"></div>
    </div>
    ${t === 'bond' ? `
      <div class="field"><label>Mode</label><select class="input" name="mode">${BOND_MODES.map(([k, l, d]) => `<option value="${k}" ${(it.mode || '802.3ad') === k ? 'selected' : ''}>${l} — ${d}</option>`).join('')}</select></div>
      <div class="row3">
        <div class="field" data-for="lacp"><label>LACP rate</label><select class="input" name="lacp_rate"><option value="slow" ${it.lacp_rate !== 'fast' ? 'selected' : ''}>slow (30s)</option><option value="fast" ${it.lacp_rate === 'fast' ? 'selected' : ''}>fast (1s)</option></select></div>
        <div class="field" data-for="hash"><label>Transmit hash</label><select class="input" name="xmit_hash_policy">${['layer2', 'layer2+3', 'layer3+4', 'encap2+3', 'encap3+4'].map((h) => `<option ${(it.xmit_hash_policy || 'layer3+4') === h ? 'selected' : ''}>${h}</option>`).join('')}</select></div>
        <div class="field"><label>Link monitor (ms)</label><input class="input" type="number" name="miimon" value="${it.miimon ?? 100}" min="0" max="10000"></div>
      </div>
      <div class="field" data-for="primary"><label>Primary NIC</label><select class="input" name="primary"><option value="">automatic</option>${it.members.map((m) => `<option ${it.primary === m ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select></div>
      <div class="field"><label>Members</label>${memberList}<div class="help">Members lose their own IP addresses. For LACP, configure the switch ports as one LACP group first.</div></div>` : ''}
    ${t === 'bridge' ? `
      <div class="field"><label>Ports</label>${memberList}<div class="help">A bridge with no ports is fine for host-only/internal networks.</div></div>
      <div class="move-ip" hidden><label class="check"><input type="checkbox" name="moveip" checked> <span>Move IP settings from <b class="mv-src"></b> to this bridge <span class="faint">(keeps the host reachable)</span></span></label></div>
      <label class="check"><input type="checkbox" name="stp" ${it.stp ? 'checked' : ''}> Spanning tree (STP) <span class="faint">— enable if the bridge could create a loop</span></label>
      <label class="check"><input type="checkbox" name="inherit_mac" ${it.inherit_mac !== false ? 'checked' : ''}> Use the first port's MAC <span class="faint">— keeps the same DHCP lease</span></label>
      <label class="check"><input type="checkbox" name="vlan_filtering" ${it.vlan_filtering ? 'checked' : ''}> VLAN-aware bridge</label>` : ''}
    ${t === 'vlan' ? `
      <div class="row2">
        <div class="field"><label>Parent interface</label><select class="input" name="parent">${parents.map((p) => `<option ${it.parent === p ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select></div>
        <div class="field"><label>VLAN ID</label><input class="input" type="number" name="vlan_id" min="1" max="4094" value="${esc(it.vlan_id || '')}" required></div>
      </div>
      <div class="help" style="margin:-6px 0 12px">Tip: to give VMs access to this VLAN, create a bridge and add the VLAN interface as its port.</div>` : ''}
    <div class="sep"></div>
    ${ipBlock(4, it.ipv4)}
    ${ipBlock(6, it.ipv6)}
    <div class="field"><label>DNS servers</label><input class="input mono" name="dns" value="${esc((it.dns || []).join(', '))}" placeholder="optional, e.g. 1.1.1.1, 9.9.9.9"><div class="help">Written to /etc/resolv.conf when a static address is used.</div></div>`;

  const title = `${editing ? 'Edit' : t === 'ethernet' ? 'Configure' : 'New'} ${t === 'bond' ? 'bond' : t === 'ethernet' ? 'NIC' : t} ${editing || t === 'ethernet' ? it.name : ''}`;
  const r = await modal({
    title, wide: true, submit: editing ? 'Update draft' : 'Add to draft', body,
    onMount: (f) => {
      const sync = () => {
        [4, 6].forEach((fam) => { $(`[data-static="${fam}"]`, f).hidden = f[`m${fam}`].value !== 'static'; });
        if (t === 'bond') {
          const m = f.mode.value;
          $('[data-for="lacp"]', f).hidden = m !== '802.3ad';
          $('[data-for="hash"]', f).hidden = !['802.3ad', 'balance-xor', 'balance-tlb', 'balance-alb'].includes(m);
          $('[data-for="primary"]', f).hidden = m !== 'active-backup';
          const sel = f.primary.value;
          f.primary.innerHTML = '<option value="">automatic</option>' + $$('input[name=mem]:checked', f).map((c) => `<option ${sel === c.value ? 'selected' : ''}>${esc(c.value)}</option>`).join('');
        }
        if (t === 'bridge') {
          const src = $$('input[name=mem]:checked', f).map((c) => S.hn.links.find((l) => l.name === c.value)).find((l) => l && l.addresses.some((a) => a.family === 'inet'));
          const box = $('.move-ip', f);
          box.hidden = !src || f.m4.value !== 'none';
          if (src) { $('.mv-src', f).textContent = src.name; box.dataset.src = src.name; }
        }
      };
      f.addEventListener('change', sync);
      sync();
      if (t === 'vlan') {
        const upd = () => { if (!editing) f.name.value = f.parent.value && f.vlan_id.value ? `${f.parent.value}.${f.vlan_id.value}`.slice(0, 15) : f.name.value; };
        f.parent.addEventListener('change', upd); f.vlan_id.addEventListener('input', upd);
      }
    },
    onSubmit: (v, f) => {
      const n = { name: v.name.trim(), type: t };
      if (t === 'bond' || t === 'bridge') n.members = $$('input[name=mem]:checked', f).map((c) => c.value);
      if (t === 'bond') {
        Object.assign(n, { mode: v.mode, miimon: +v.miimon || 0 });
        if (v.mode === '802.3ad') n.lacp_rate = v.lacp_rate;
        if (['802.3ad', 'balance-xor', 'balance-tlb', 'balance-alb'].includes(v.mode)) n.xmit_hash_policy = v.xmit_hash_policy;
        if (v.mode === 'active-backup' && v.primary) n.primary = v.primary;
        if (!n.members.length) throw new Error('Select at least one member NIC');
      }
      if (t === 'bridge') Object.assign(n, { stp: !!v.stp, inherit_mac: !!v.inherit_mac, vlan_filtering: !!v.vlan_filtering });
      if (t === 'vlan') Object.assign(n, { parent: v.parent, vlan_id: +v.vlan_id });
      if (v.mtu) n.mtu = +v.mtu;
      const lines = (s) => s.split(/[\n,]+/).map((x) => x.trim()).filter(Boolean);
      n.ipv4 = { method: v.m4 };
      if (v.m4 === 'static') { n.ipv4.addresses = lines(v.a4); if (v.g4.trim()) n.ipv4.gateway = v.g4.trim(); }
      n.ipv6 = { method: v.m6 };
      if (v.m6 === 'static') { n.ipv6.addresses = lines(v.a6); if (v.g6.trim()) n.ipv6.gateway = v.g6.trim(); }
      const dns = lines(v.dns); if (dns.length) n.dns = dns;
      // Move the host's IP from a port onto the bridge.
      const mv = $('.move-ip', f);
      if (t === 'bridge' && mv && !mv.hidden && v.moveip) {
        const src = S.hn.links.find((l) => l.name === mv.dataset.src);
        const v4 = src.addresses.filter((a) => a.family === 'inet');
        n.ipv4 = v4.some((a) => a.dynamic) ? { method: 'dhcp' } : { method: 'static', addresses: v4.map((a) => a.address), ...(gwFor(src.name) ? { gateway: gwFor(src.name) } : {}) };
      }
      if (!/^[A-Za-z][A-Za-z0-9_.-]{0,14}$/.test(n.name)) throw new Error('Invalid name (max 15 chars: letters, digits, . _ -)');
      if (!editing && S.draft.interfaces.some((i) => i.name === n.name)) throw new Error(`${n.name} is already in the configuration`);
      // Draft bookkeeping: members can't keep their own IP entries; gateway is exclusive.
      let ifs = S.draft.interfaces.filter((i) => i.name !== n.name);
      const mem = new Set(n.members || []);
      ifs = ifs.filter((i) => !(i.type === 'ethernet' && mem.has(i.name)));
      ifs.forEach((i) => { if (i.members) i.members = i.members.filter((m) => !mem.has(m)); });
      if (n.ipv4.gateway) ifs.forEach((i) => { if (i.ipv4?.gateway) delete i.ipv4.gateway; });
      if (n.ipv6.gateway) ifs.forEach((i) => { if (i.ipv6?.gateway) delete i.ipv6.gateway; });
      const idx = S.draft.interfaces.findIndex((i) => i.name === n.name);
      if (idx >= 0) ifs.splice(Math.min(idx, ifs.length), 0, n); else ifs.push(n);
      S.draft.interfaces = ifs;
      return n;
    },
  });
  if (r) drawHostNet();
}

async function hnReview() {
  let p;
  try { p = await POST('/api/hostnet/plan', { config: S.draft }); }
  catch (e) { return toast(e.message, 'bad'); }
  const touchesGw = S.hn.routes.some((r) => r.gateway && p.commands.some((c) => c.includes(` ${r.dev} `) || c.endsWith(` ${r.dev}`)));
  const r = await modal({
    title: 'Apply network changes', wide: true, submit: 'Apply now',
    body: `${touchesGw ? `<div class="banner warn" style="margin-bottom:14px">${icon('warn', 18)}<div>These changes touch the interface carrying your default route. You may lose this connection briefly. If the host's IP changes, browse to the new address before the timer runs out.</div></div>` : ''}
      <p>VirtDeck will run the commands below. You then have to <b>confirm</b> the change; otherwise it is <b>rolled back automatically</b>.</p>
      <pre class="code">${esc(p.commands.join('\n') || '# nothing to do')}</pre>
      <div class="field" style="max-width:260px"><label>Roll back automatically after</label><select class="input" name="timeout"><option value="60">60 seconds</option><option value="120" selected>2 minutes</option><option value="300">5 minutes</option></select></div>`,
    onSubmit: (v) => POST('/api/hostnet/apply', { config: S.draft, timeout: +v.timeout }),
  });
  if (r) { toast('Applied — confirm to keep it', 'ok'); S.draftBase = cfgKey(S.draft); refresh(); }
}

async function hnExport() {
  const fmt = { v: 'ifupdown' };
  const load = async (f) => (await POST('/api/hostnet/export', { config: S.draft, format: f })).text;
  let text;
  try { text = await load(fmt.v); } catch (e) { return toast(e.message, 'bad'); }
  modal({
    title: 'Export configuration', wide: true, submit: null, cancel: 'Close',
    body: `<div class="seg" style="margin-bottom:12px"><button type="button" class="on" data-f="ifupdown">ifupdown-ng (Alpine)</button><button type="button" data-f="shell">Shell (ip commands)</button></div>
      <pre class="code" id="exp">${esc(text)}</pre><button type="button" class="btn sm" id="exp-copy">${icon('copy', 14)} Copy</button>
      <p class="faint" style="font-size:12px;margin-top:10px">VirtDeck already re-applies its config at boot. Use this if you'd rather hand it to the distro's own networking.</p>`,
    onMount: (f) => {
      $$('[data-f]', f).forEach((b) => (b.onclick = async () => { $$('[data-f]', f).forEach((x) => x.classList.toggle('on', x === b)); $('#exp', f).textContent = await load(b.dataset.f); }));
      $('#exp-copy', f).onclick = () => navigator.clipboard?.writeText($('#exp', f).textContent).then(() => toast('Copied', 'ok'));
    },
  });
}

/* ------------------------------------------------------------------- boot */
$('#theme-btn').onclick = () => {
  const t = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('vd-theme', t); } catch { /* */ }
};
$('#menu-btn').onclick = () => $('#sidebar').classList.toggle('open');
window.addEventListener('hashchange', navigate);
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });

(async () => {
  try { await loadHost(); } catch (e) { toast(e.message, 'bad'); }
  await navigate();
  pollTimer = setInterval(() => {
    if ($('.modal-back') || $('.menu')) return; // don't disturb open dialogs
    const tab = current?.params?.[1];
    if (current?.name === 'machines' && ['console', 'xml', 'settings'].includes(tab)) return pollPower();
    refresh();
  }, 3000);
})();
