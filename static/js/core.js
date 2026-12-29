// MediaExtract — noyau de l'interface : API, état, icônes, notifications, fenêtres.
export const T = window.ME.token;

// ── API ────────────────────────────────────────────────────────────────
export async function api(path, data, method) {
  const opt = { method: method || (data !== undefined ? 'POST' : 'GET'), headers: { 'X-ME-Token': T } };
  if (data instanceof FormData) opt.body = data;
  else if (data !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(data); }
  const r = await fetch(path, opt);
  let j = null;
  try { j = await r.json(); } catch (e) { j = { ok: r.ok }; }
  if (!r.ok && j && j.error) throw new Error(j.error);
  return j;
}
export const withT = (url) => url + (url.includes('?') ? '&' : '?') + 't=' + encodeURIComponent(T);
export const mediaUrl = (p) => withT('/api/media?path=' + encodeURIComponent(p));
export const thumbUrl = (p) => withT('/api/library/thumb?path=' + encodeURIComponent(p));

// ── Navigation (définie par main.js) ───────────────────────────────────
export let go = () => {};
export function setRouter(fn) { go = fn; }

// ── État partagé + bus d'événements ────────────────────────────────────
export const state = { settings: {}, downloads: new Map(), summary: {}, jobs: new Map(), subs: [], tools: {}, view: null };
const listeners = {};
export function on(type, fn) { (listeners[type] = listeners[type] || []).push(fn); }
export function emit(type, data) { (listeners[type] || []).forEach(fn => { try { fn(data); } catch (e) { console.error(e); } }); }

export function connectEvents() {
  let es;
  const open = () => {
    es = new EventSource(withT('/api/events'));
    es.onmessage = (m) => {
      let msg; try { msg = JSON.parse(m.data); } catch (e) { return; }
      emit('sse:' + msg.type, msg.data);
    };
    es.onerror = () => { es.close(); setTimeout(open, 1500); emit('offline'); };
    es.onopen = () => emit('online');
  };
  open();
}

// ── Utilitaires ────────────────────────────────────────────────────────
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
export function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
export function fmtSize(b) {
  if (!b) return '';
  const u = ['o', 'Ko', 'Mo', 'Go', 'To']; let i = 0; b = Number(b);
  while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
  return (i === 0 ? b.toFixed(0) : b.toFixed(b < 10 ? 2 : 1)).replace('.', ',') + ' ' + u[i];
}
export function fmtDur(s) {
  s = Math.round(s || 0); if (!s) return '';
  const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`;
}
export function fmtNum(n) { if (n == null) return ''; if (n >= 1e9) return (n / 1e9).toFixed(1).replace('.', ',') + ' Md'; if (n >= 1e6) return (n / 1e6).toFixed(1).replace('.', ',') + ' M'; if (n >= 1e3) return Math.round(n / 1e3) + ' k'; return String(n); }
export function ago(ts) {
  if (!ts) return '';
  const d = (Date.now() / 1000 - ts);
  if (d < 60) return "à l'instant"; if (d < 3600) return `il y a ${Math.floor(d / 60)} min`;
  if (d < 86400) return `il y a ${Math.floor(d / 3600)} h`; if (d < 86400 * 30) return `il y a ${Math.floor(d / 86400)} j`;
  return new Date(ts * 1000).toLocaleDateString('fr-FR');
}
export function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
export function extractUrls(text) {
  const out = [];
  (String(text || '').match(/(?:https?:\/\/|www\.)[^\s<>"']+/gi) || []).forEach(u => {
    u = u.replace(/[).,;\]]+$/, ''); if (!/^https?:/i.test(u)) u = 'https://' + u;
    if (!out.includes(u)) out.push(u);
  });
  return out;
}
export function basename(p) { return String(p || '').split(/[\\/]/).pop(); }

// ── Icônes (traits SVG) ────────────────────────────────────────────────
const P = {
  usb: ['M8 13V4h8v9', 'M6 13h12v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4z', 'M10.5 7.5h.01', 'M13.5 7.5h.01'],
  mute: ['M11 5 6 9H3v6h3l5 4z', 'm16 9 5 6', 'm21 9-5 6'],
  home: ['m3 11 9-8 9 8', 'M5 10v11h14V10'],
  download: ['M12 3v12', 'm7 10 5 5 5-5', 'M5 21h14'],
  queue: ['M3 6h12', 'M3 12h12', 'M3 18h8', 'm17 14 3 3 3-3', 'M20 9v8'],
  globe: ['M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20z', 'M2 12h20', 'M12 2a15 15 0 0 1 4 10 15 15 0 0 1-4 10 15 15 0 0 1-4-10 15 15 0 0 1 4-10z'],
  search: ['M11 3a8 8 0 1 0 0 16 8 8 0 1 0 0-16z', 'm21 21-4.3-4.3'],
  library: ['M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z', 'm10 11 4 2.5-4 2.5z'],
  convert: ['M21 12a9 9 0 0 0-15-6.7L3 8', 'M3 3v5h5', 'M3 12a9 9 0 0 0 15 6.7l3-2.7', 'M21 21v-5h-5'],
  compress: ['M4 14h6v6', 'M20 10h-6V4', 'm14 10 7-7', 'm3 21 7-7'],
  rss: ['M4 11a9 9 0 0 1 9 9', 'M4 4a16 16 0 0 1 16 16', 'M5 18.5a.5.5 0 1 0 1 0 .5.5 0 1 0-1 0'],
  sheet: ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'M8 13h8', 'M8 17h8', 'M12 11v8'],
  book: ['M4 19.5A2.5 2.5 0 0 1 6.5 17H20', 'M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z', 'M9 7h7', 'M9 11h5'],
  sliders: ['M4 21v-7', 'M4 10V3', 'M12 21v-9', 'M12 8V3', 'M20 21v-5', 'M20 12V3', 'M1 14h6', 'M9 8h6', 'M17 16h6'],
  play: ['M7 4.5v15l12-7.5z'],
  pause: ['M7 4h3.5v16H7z', 'M13.5 4H17v16h-3.5z'],
  x: ['M18 6 6 18', 'm6 6 12 12'],
  check: ['M20 6 9 17l-5-5'],
  trash: ['M3 6h18', 'M8 6V4h8v2', 'M19 6l-1 14H6L5 6', 'M10 11v6', 'M14 11v6'],
  folder: ['M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'],
  folderOpen: ['M3 7V5a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v2', 'M3 9h18l-2 10H5z'],
  external: ['M15 3h6v6', 'M10 14 21 3', 'M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'],
  retry: ['M3 12a9 9 0 1 0 3-6.7L3 8', 'M3 3v5h5'],
  music: ['M9 18V5l12-2v13', 'M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', 'M18 19a3 3 0 1 0 0-6 3 3 0 0 0 0 6z'],
  film: ['M3 3h18v18H3z', 'M7 3v18', 'M17 3v18', 'M3 8h4', 'M3 16h4', 'M17 8h4', 'M17 16h4', 'M3 12h18'],
  image: ['M3 5h18v14H3z', 'm3 16 5-5 5 5', 'm14 14 2-2 5 5', 'M15.5 8.5h.01'],
  sparkles: ['M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z', 'M19 3v4', 'M21 5h-4', 'M5 17v4', 'M7 19H3'],
  phone: ['M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z', 'M11 18h2'],
  disc: ['M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20z', 'M12 10a2 2 0 1 0 0 4 2 2 0 1 0 0-4z'],
  clipboard: ['M9 2h6v4H9z', 'M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2', 'M9 13h6', 'M9 17h4'],
  link: ['M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7', 'M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7'],
  scissors: ['M6 3a3 3 0 1 0 0 6 3 3 0 1 0 0-6z', 'M6 15a3 3 0 1 0 0 6 3 3 0 1 0 0-6z', 'M20 4 8.1 15.9', 'M14.5 14.5 20 20', 'M8.1 8.1 12 12'],
  cc: ['M3 5h18v14H3z', 'M10 10.2a2.2 2.2 0 1 0 0 3.6', 'M17 10.2a2.2 2.2 0 1 0 0 3.6'],
  shield: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z', 'm9 12 2 2 4-4'],
  palette: ['M12 2a10 10 0 1 0 0 20c1 0 1.5-.8 1.5-1.5 0-.4-.2-.8-.4-1-.3-.3-.4-.6-.4-1 0-.8.7-1.5 1.5-1.5H16a6 6 0 0 0 6-6c0-4.4-4.5-8-10-8z', 'M7.5 10.5h.01', 'M10.5 7h.01', 'M15.5 7.5h.01'],
  bell: ['M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9', 'M10.3 21a1.9 1.9 0 0 0 3.4 0'],
  cpu: ['M5 5h14v14H5z', 'M9 9h6v6H9z', 'M9 1v4', 'M15 1v4', 'M9 19v4', 'M15 19v4', 'M19 9h4', 'M19 15h4', 'M1 9h4', 'M1 15h4'],
  keyboard: ['M2 6h20v12H2z', 'M6 10h.01', 'M10 10h.01', 'M14 10h.01', 'M18 10h.01', 'M7 14h10'],
  info: ['M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20z', 'M12 16v-4', 'M12 8h.01'],
  database: ['M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3z', 'M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6', 'M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'],
  wifi: ['M5 12.5a10 10 0 0 1 14 0', 'M8.5 16a5 5 0 0 1 7 0', 'M2 9a15 15 0 0 1 20 0', 'M12 20h.01'],
  command: ['M15 6v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3'],
  plus: ['M12 5v14', 'M5 12h14'],
  up: ['M12 19V5', 'm5 12 7-7 7 7'],
  chevronDown: ['m6 9 6 6 6-6'],
  chevronRight: ['m9 6 6 6-6 6'],
  chevronLeft: ['m15 6-6 6 6 6'],
  clock: ['M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20z', 'M12 6v6l4 2'],
  zap: ['M13 2 3 14h9l-1 8 10-12h-9z'],
  eye: ['M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z', 'M12 9a3 3 0 1 0 0 6 3 3 0 1 0 0-6z'],
  edit: ['M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z'],
  copy: ['M8 8h12v12H8z', 'M4 16V4h12'],
  upload: ['M12 21V9', 'm7 14 5-5 5 5', 'M5 3h14'],
  moon: ['M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z'],
  sun: ['M12 7a5 5 0 1 0 0 10 5 5 0 1 0 0-10z', 'M12 1v2', 'M12 21v2', 'M4.2 4.2l1.4 1.4', 'M18.4 18.4l1.4 1.4', 'M1 12h2', 'M21 12h2', 'M4.2 19.8l1.4-1.4', 'M18.4 5.6l1.4-1.4'],
  power: ['M12 2v10', 'M18.4 6.6a9 9 0 1 1-12.8 0'],
  star: ['M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z'],
  grid: ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M14 14h7v7h-7z', 'M3 14h7v7H3z'],
  rows: ['M3 5h18', 'M3 12h18', 'M3 19h18'],
  calendar: ['M3 5h18v16H3z', 'M16 3v4', 'M8 3v4', 'M3 10h18'],
  wand: ['M15 4V2', 'M15 16v-2', 'M8 9h2', 'M20 9h2', 'M17.8 11.8 19 13', 'M15 9h.01', 'M17.8 6.2 19 5', 'm3 21 9-9', 'M12.2 6.2 11 5'],
  cap: ['M22 10 12 5 2 10l10 5 10-5z', 'M6 12v5c3 3 9 3 12 0v-5'],
  chart: ['M3 3v18h18', 'm7 15 4-6 4 3 5-7'],
  menu: ['M3 6h18', 'M3 12h18', 'M3 18h18'],
  sidebar: ['M3 3h18v18H3z', 'M9 3v18'],
  more: ['M12 6h.01', 'M12 12h.01', 'M12 18h.01'],
  lock: ['M5 11h14v10H5z', 'M8 11V7a4 4 0 0 1 8 0v4'],
  user: ['M20 21a8 8 0 0 0-16 0', 'M12 3a5 5 0 1 0 0 10 5 5 0 1 0 0-10z'],
  layers: ['m12 2 10 5-10 5L2 7z', 'm2 17 10 5 10-5', 'm2 12 10 5 10-5'],
  tor: ['M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20z', 'M12 6a6 6 0 1 0 0 12 6 6 0 1 0 0-12z', 'M12 10a2 2 0 1 0 0 4 2 2 0 1 0 0-4z'],
  gift: ['M3 8h18v4H3z', 'M5 12h14v9H5z', 'M12 8v13', 'M12 8S10 3 7.5 4 9 8 12 8z', 'M12 8s2-5 4.5-4S15 8 12 8z'],
};
export function icon(name, size = 18, sw = 2) {
  const d = P[name] || P.info;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d.map(p => `<path d="${p}"/>`).join('')}</svg>`;
}

// ── Notifications ──────────────────────────────────────────────────────
export function toast(msg, level = 'info', opts = {}) {
  const box = document.getElementById('toasts');
  const t = document.createElement('div');
  t.className = 'toast glass ' + level;
  const ic = level === 'success' ? 'check' : level === 'error' ? 'x' : opts.icon || 'info';
  t.innerHTML = `<div class="tic">${icon(ic, 16, 2.6)}</div><div class="tb"><div>${esc(msg)}</div>${opts.actions ? '<div class="tacts"></div>' : ''}</div><button class="btn icon sm ghost">${icon('x', 14)}</button>`;
  const close = () => { t.classList.add('out'); setTimeout(() => t.remove(), 260); };
  t.querySelector('.btn.ghost').onclick = close;
  (opts.actions || []).forEach(a => {
    const b = document.createElement('button');
    b.className = 'btn sm ' + (a.primary ? 'primary' : 'outline');
    b.innerHTML = (a.icon ? icon(a.icon, 14) : '') + esc(a.label);
    b.onclick = () => { a.run(); close(); };
    t.querySelector('.tacts').appendChild(b);
  });
  box.appendChild(t);
  while (box.children.length > 5) box.firstChild.remove();
  setTimeout(close, opts.duration || (opts.actions ? 12000 : 4200));
  return t;
}

// ── Fenêtres modales ───────────────────────────────────────────────────
export function modal({ title, body = '', footer = '', size = '', icon: ic, onClose } = {}) {
  const wrap = document.createElement('div');
  wrap.className = 'modal-wrap';
  wrap.innerHTML = `<div class="modal ${size}" role="dialog" aria-modal="true">
    <div class="modal-hd">${ic ? `<div class="ji" style="width:36px;height:36px;border-radius:11px;display:flex;align-items:center;justify-content:center;background:rgba(var(--accent-rgb),.18);color:var(--accent)">${icon(ic, 18)}</div>` : ''}<h3 class="grow">${esc(title || '')}</h3><button class="btn icon sm ghost" data-close>${icon('x', 16)}</button></div>
    <div class="modal-bd"></div>${footer !== null ? '<div class="modal-ft"></div>' : ''}</div>`;
  const bd = wrap.querySelector('.modal-bd');
  if (typeof body === 'string') bd.innerHTML = body; else if (body) bd.appendChild(body);
  const ft = wrap.querySelector('.modal-ft');
  if (ft) { if (typeof footer === 'string') ft.innerHTML = footer; else if (footer) ft.appendChild(footer); if (!footer) ft.remove(); }
  const close = () => { wrap.remove(); document.removeEventListener('keydown', onKey, true); onClose && onClose(); };
  const onKey = (e) => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
  document.addEventListener('keydown', onKey, true);
  wrap.addEventListener('mousedown', (e) => { if (e.target === wrap) close(); });
  wrap.querySelectorAll('[data-close]').forEach(b => b.onclick = close);
  document.body.appendChild(wrap);
  return { el: wrap, body: bd, footer: ft, close };
}
export function confirmBox(title, message, { ok = 'Confirmer', danger = false, check } = {}) {
  return new Promise(res => {
    const m = modal({
      title, icon: danger ? 'trash' : 'info',
      body: `<p style="color:var(--text-2);font-size:.9rem">${esc(message)}</p>${check ? `<label class="row small" style="margin-top:14px;cursor:pointer"><input type="checkbox" id="cbx" style="accent-color:var(--accent);width:16px;height:16px"> ${esc(check)}</label>` : ''}`,
      footer: `<button class="btn ghost" data-r="0">Annuler</button><button class="btn ${danger ? 'danger' : 'primary'}" data-r="1">${esc(ok)}</button>`,
      onClose: () => res(null)
    });
    m.footer.querySelectorAll('[data-r]').forEach(b => b.onclick = () => {
      const v = b.dataset.r === '1' ? { ok: true, checked: !!(m.body.querySelector('#cbx') || {}).checked } : null;
      m.el.remove(); res(v);
    });
    setTimeout(() => m.footer.querySelector('[data-r="1"]').focus(), 50);
  });
}
export function promptBox(title, { value = '', placeholder = '', ok = 'Valider', label = '' } = {}) {
  return new Promise(res => {
    const m = modal({
      title, icon: 'edit',
      body: `${label ? `<div class="small muted" style="margin-bottom:8px">${esc(label)}</div>` : ''}<input class="input" id="pin" value="${esc(value)}" placeholder="${esc(placeholder)}">`,
      footer: `<button class="btn ghost" data-r="0">Annuler</button><button class="btn primary" data-r="1">${esc(ok)}</button>`,
      onClose: () => res(null)
    });
    const inp = m.body.querySelector('#pin');
    const done = (v) => { m.el.remove(); res(v); };
    m.footer.querySelector('[data-r="0"]').onclick = () => done(null);
    m.footer.querySelector('[data-r="1"]').onclick = () => done(inp.value.trim());
    inp.onkeydown = (e) => { if (e.key === 'Enter') done(inp.value.trim()); };
    setTimeout(() => { inp.focus(); inp.select(); }, 50);
  });
}

// Menu contextuel
export function contextMenu(x, y, items) {
  document.querySelectorAll('.ctx').forEach(e => e.remove());
  const m = document.createElement('div');
  m.className = 'ctx';
  items.forEach(it => {
    if (it === '-') { m.appendChild(document.createElement('hr')); return; }
    const b = document.createElement('button');
    b.innerHTML = icon(it.icon || 'chevronRight', 15) + `<span>${esc(it.label)}</span>`;
    if (it.danger) b.style.color = 'var(--err)';
    b.onclick = () => { m.remove(); it.run(); };
    m.appendChild(b);
  });
  document.body.appendChild(m);
  const r = m.getBoundingClientRect();
  m.style.left = Math.min(x, innerWidth - r.width - 8) + 'px';
  m.style.top = Math.min(y, innerHeight - r.height - 8) + 'px';
  setTimeout(() => document.addEventListener('mousedown', function h(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener('mousedown', h); } }), 0);
}

// ── Actions communes ───────────────────────────────────────────────────
const opened = (r) => { if (r && r.message) toast(r.message, r.ok ? 'info' : 'error', { duration: 8000 }); return r; };
export const openFile = (p) => api('/api/open-file', { path: p }).then(opened);
export const reveal = (p) => api('/api/reveal', { path: p }).then(opened);
export const openFolder = (p, kind) => api('/api/open-folder', p ? { path: p } : { kind: kind || 'video' }).then(opened);

export async function saveSettings(patch, quiet) {
  const r = await api('/api/settings', patch);
  state.settings = r.settings;
  emit('settings', state.settings);
  if (!quiet) toast('Réglage enregistré', 'success', { duration: 1600 });
  return r.settings;
}

export function chime() {
  if (state.settings.notify_sound === false) return;
  try {
    const ac = new (window.AudioContext || window.webkitAudioContext)();
    [[660, 0], [880, .12], [1320, .24]].forEach(([f, t]) => {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = 'sine'; o.frequency.value = f; o.connect(g); g.connect(ac.destination);
      g.gain.setValueAtTime(0, ac.currentTime + t); g.gain.linearRampToValueAtTime(.14, ac.currentTime + t + .02);
      g.gain.exponentialRampToValueAtTime(.001, ac.currentTime + t + .35);
      o.start(ac.currentTime + t); o.stop(ac.currentTime + t + .4);
    });
  } catch (e) { }
}
