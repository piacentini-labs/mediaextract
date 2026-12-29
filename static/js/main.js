// MediaExtract — application : navigation, temps réel, raccourcis, glisser-déposer.
import { api, state, on, emit, connectEvents, icon, toast, esc, setRouter, go, openFile, reveal, openFolder, chime, extractUrls, saveSettings, fmtSize } from './core.js';
import { applyAppearance, THEMES } from './theme.js';
import { openPalette } from './palette.js';
import { folderShortcuts } from './folders.js';
import { maybeOnboard } from './onboarding.js';
import home from './views/home.js';
import queue from './views/queue.js';
import online from './views/online.js';
import search from './views/search.js';
import library from './views/library.js';
import convert from './views/convert.js';
import compress from './views/compress.js';
import subs from './views/subs.js';
import importer from './views/import.js';
import tutorials from './views/tutorials.js';
import settingsView from './views/settings.js';

export const VIEWS = [
  { sep: 'Télécharger' },
  home, queue, online, search,
  { sep: 'Médiathèque & outils' },
  library, convert, compress, subs, importer,
  { sep: 'Aide & réglages' },
  tutorials, settingsView,
];
const byId = {};
VIEWS.forEach(v => { if (v.id) byId[v.id] = v; });

// ── Navigation ─────────────────────────────────────────────────────────
function buildNav() {
  const nav = document.getElementById('nav');
  let n = 0;
  nav.innerHTML = VIEWS.map(v => {
    if (v.sep) return `<div class="nav-sep">${esc(v.sep)}</div>`;
    n++;
    return `<div class="nav-item ${['subs', 'import', 'search'].includes(v.id) ? 'pro' : ''}" data-view="${v.id}" data-tour="nav-${v.id}" title="${esc(v.title)}">${icon(v.icon, 19)}<span>${esc(v.title)}</span><b class="nav-badge hidden" id="badge-${v.id}"></b><span class="nav-kbd">${n <= 9 ? 'Ctrl+' + n : ''}</span></div>`;
  }).join('');
  nav.addEventListener('click', e => { const it = e.target.closest('.nav-item'); if (it) go(it.dataset.view); });
  const content = document.getElementById('content');
  VIEWS.forEach(v => {
    if (!v.id) return;
    const el = document.createElement('section');
    el.className = 'view'; el.id = 'view-' + v.id;
    content.appendChild(el);
    v.el = el;
  });
}

const mounted = new Set();
function navigate(id, params) {
  const v = byId[id] || home;
  if (!mounted.has(v.id)) { v.mount(v.el); mounted.add(v.id); }
  if (state.view !== v.id) {
    const prev = byId[state.view];
    if (prev && prev.hide) prev.hide();
    document.querySelectorAll('.view').forEach(x => x.classList.toggle('active', x === v.el));
    document.querySelectorAll('.nav-item[data-view]').forEach(x => x.classList.toggle('active', x.dataset.view === v.id));
    document.getElementById('content').scrollTop = 0;
  }
  state.view = v.id;
  document.getElementById('pageTitle').textContent = v.title;
  document.getElementById('pageSub').textContent = v.sub || '';
  if (v.show) v.show(params || {});
  try { sessionStorage.setItem('me_view', v.id); } catch (e) { }
}
setRouter(navigate);

// ── Barre latérale : état des téléchargements ──────────────────────────
function updateSidebar() {
  const s = state.summary || {};
  const active = (s.active || 0) + (s.queued || 0);
  const b = document.getElementById('badge-queue');
  b.textContent = active || (s.errors ? '!' : '');
  b.classList.toggle('hidden', !active && !s.errors);
  b.classList.toggle('err', !active && !!s.errors);
  const items = [...state.downloads.values()].filter(d => ['downloading', 'processing', 'starting'].includes(d.status));
  const pct = items.length ? items.reduce((a, d) => a + (d.progress || 0), 0) / items.length : 0;
  const box = document.getElementById('sbStatus');
  if (active) {
    box.innerHTML = `<div class="sb-status-row">${icon('download', 15)}<span><b>${s.active || 0}</b> en cours${s.queued ? ` · ${s.queued} en attente` : ''}</span></div>
      <div class="progress"><i style="width:${pct.toFixed(1)}%"></i></div>
      <div class="sb-status-row"><span class="grow">${s.speed || 'Préparation…'}</span><b>${pct.toFixed(0)} %</b></div>`;
  } else {
    box.innerHTML = `<div class="sb-status-row">${icon('check', 15)}<span>${s.done ? `<b>${s.done}</b> téléchargement(s) terminé(s)` : 'Prêt à télécharger'}</span></div>
      <div class="sb-status-row tiny">${state.tools.ffmpeg ? '' : '⚠ FFmpeg introuvable · '}${state.tools.edge ? 'Navigateur intégré actif' : 'Mode navigateur externe'}</div>`;
  }
  document.title = active ? `(${pct.toFixed(0)} %) MediaExtract` : 'MediaExtract';
}

// ── Temps réel ─────────────────────────────────────────────────────────
function wireEvents() {
  on('sse:downloads', d => {
    (d.items || []).forEach(it => state.downloads.set(it.id, it));
    (d.removed || []).forEach(id => state.downloads.delete(id));
    if (d.summary) state.summary = d.summary;
    emit('downloads', d);
    updateSidebar();
  });
  on('sse:jobs', d => {
    (d.items || []).forEach(j => state.jobs.set(j.id, j));
    (d.removed || []).forEach(id => state.jobs.delete(id));
    emit('jobs', d);
  });
  on('sse:toast', d => {
    const acts = [];
    if (d.action && d.action.open) acts.push({ label: 'Ouvrir', icon: 'play', primary: true, run: () => openFile(d.action.open) });
    toast(d.message, d.level || 'info', acts.length ? { actions: acts } : {});
  });
  on('sse:finished', d => {
    if (!((state.summary.active || 0) + (state.summary.queued || 0))) chime();
    toast(`Terminé : ${d.title}`, 'success', {
      actions: d.path ? [{ label: 'Lire', icon: 'play', primary: true, run: () => openFile(d.path) },
                        { label: 'Dossier', icon: 'folder', run: () => reveal(d.path) }] : [], duration: 7000
    });
  });
  on('sse:clipboard', d => {
    const urls = d.urls || [];
    emit('clipboard', urls);
    toast(urls.length > 1 ? `${urls.length} liens copiés détectés` : `Lien copié détecté : ${urls[0]}`, 'info', {
      icon: 'clipboard', actions: [
        { label: 'Télécharger', icon: 'download', primary: true, run: () => import('./actions.js').then(m => m.downloadUrls(urls)) },
        { label: 'Analyser', icon: 'search', run: () => go('home', { text: urls.join('\n'), analyze: true }) }]
    });
  });
  on('sse:captured', d => { emit('captured', d); toast(`${(d.videos || []).length} vidéo(s) et ${(d.images || []).length} image(s) capturées`, 'success', { actions: [{ label: 'Voir', primary: true, run: () => go('online', { captured: true }) }] }); });
  on('sse:settings', s => { state.settings = s; applyAppearance(s.appearance, s.mode); syncMode(); emit('settings', s); });
  on('sse:subscriptions', list => { state.subs = list; emit('subs', list); });
  on('settings', s => { applyAppearance(s.appearance, s.mode); syncMode(); });
  let wasOffline = false;
  on('offline', () => { wasOffline = true; });
  on('online', () => { if (wasOffline) { wasOffline = false; loadState(); } });
}

async function loadState() {
  const st = await api('/api/state');
  state.settings = st.settings;
  state.summary = st.summary;
  state.tools = st.tools;
  state.downloads = new Map(st.downloads.map(d => [d.id, d]));
  state.jobs = new Map(st.jobs.map(j => [j.id, j]));
  state.subs = st.subscriptions;
  state.home = st.home;
  applyAppearance(st.settings.appearance, st.settings.mode);
  document.documentElement.dataset.help = st.settings.help_notes === false ? 'off' : 'on';
  syncMode();
  updateSidebar();
  emit('state', st);
}

function syncMode() {
  const m = state.settings.mode || 'simple';
  document.querySelectorAll('#modeSwitch button').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
  document.documentElement.dataset.help = state.settings.help_notes === false ? 'off' : 'on';
}

// ── Raccourcis clavier ─────────────────────────────────────────────────
function inField(e) { const t = e.target; return t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName)); }
function wireKeys() {
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); return; }
    if ((e.ctrlKey || e.metaKey) && e.key === ',') { e.preventDefault(); go('settings'); return; }
    if (e.key === 'F1') { e.preventDefault(); go('tutorials'); return; }
    if ((e.ctrlKey || e.metaKey) && /^[1-9]$/.test(e.key)) {
      const ids = VIEWS.filter(v => v.id).map(v => v.id);
      const id = ids[Number(e.key) - 1]; if (id) { e.preventDefault(); go(id); } return;
    }
  });
  // Ctrl+V n'importe où : les liens collés partent dans « Télécharger »
  document.addEventListener('paste', e => {
    if (inField(e)) return;
    const text = (e.clipboardData || window.clipboardData).getData('text');
    const urls = extractUrls(text);
    if (urls.length) { e.preventDefault(); go('home', { text: urls.join('\n'), analyze: urls.length === 1 }); }
  });
}

// ── Glisser-déposer (liens, texte, fichiers de liste) ──────────────────
function wireDrop() {
  let ov = null, depth = 0;
  const show = () => { if (ov) return; ov = document.createElement('div'); ov.className = 'drop-overlay'; ov.innerHTML = `${icon('download', 46)}<div>Déposez des liens ou un fichier de liste (CSV, Excel, Word, TXT)</div>`; document.body.appendChild(ov); };
  const hide = () => { if (ov) { ov.remove(); ov = null; } depth = 0; };
  window.addEventListener('dragenter', e => { if ([...(e.dataTransfer.types || [])].some(t => ['Files', 'text/uri-list', 'text/plain'].includes(t))) { depth++; show(); } });
  window.addEventListener('dragleave', () => { depth--; if (depth <= 0) hide(); });
  window.addEventListener('dragover', e => e.preventDefault());
  window.addEventListener('drop', e => {
    e.preventDefault(); hide();
    const files = [...(e.dataTransfer.files || [])];
    const list = files.find(f => /\.(csv|xlsx|xls|ods|docx|txt|tsv)$/i.test(f.name));
    if (list) { go('import', { file: list }); return; }
    if (files.length) { toast('Pour convertir ou compresser un fichier, utilisez « Parcourir » dans Conversion / Compresseur.', 'info'); return; }
    const text = e.dataTransfer.getData('text/uri-list') || e.dataTransfer.getData('text/plain');
    const urls = extractUrls(text);
    if (urls.length) go('home', { text: urls.join('\n'), analyze: urls.length === 1 });
  });
}

// ── Démarrage ──────────────────────────────────────────────────────────
async function boot() {
  applyAppearance(window.ME.boot.appearance, window.ME.boot.mode);
  buildNav();
  document.querySelector('#cmdBtn .ico-search').outerHTML = icon('search', 16);
  document.getElementById('cmdBtn').onclick = () => openPalette();
  document.getElementById('folderBtn').innerHTML = icon('folderOpen', 19);
  document.getElementById('folderBtn').onclick = (e) => folderShortcuts(e);
  document.getElementById('themeBtn').innerHTML = icon('palette', 19);
  document.getElementById('themeBtn').onclick = async () => {
    const cur = state.settings.appearance.theme;
    const i = THEMES.findIndex(t => t.id === cur);
    const next = THEMES[(i + 1) % THEMES.length];
    await saveSettings({ appearance: { theme: next.id } }, true);
    toast('Thème : ' + next.name, 'info', { icon: 'palette', duration: 1500 });
  };
  document.getElementById('sbCompactBtn').innerHTML = icon('sidebar', 16);
  document.getElementById('sbCompactBtn').onclick = () => saveSettings({ appearance: { sidebar_compact: !state.settings.appearance.sidebar_compact } }, true);
  document.getElementById('sbStatus').onclick = () => go('queue');
  document.querySelectorAll('#modeSwitch button').forEach(b => b.onclick = async () => {
    await saveSettings({ mode: b.dataset.mode }, true);
    toast(b.dataset.mode === 'pro' ? 'Mode Pro : toutes les options avancées sont visibles' : 'Mode Simple : l’essentiel, sans réglages techniques', 'info', { icon: 'sliders' });
  });
  wireEvents(); wireKeys(); wireDrop();
  window.addEventListener('focus', () => api('/api/ui/focus', { focused: true }).catch(() => { }));
  window.addEventListener('blur', () => api('/api/ui/focus', { focused: false }).catch(() => { }));
  try { await loadState(); } catch (e) { toast('Connexion au moteur impossible : ' + e.message, 'error'); }
  connectEvents();
  const params = new URLSearchParams(location.search);
  let start = 'home';
  try { start = sessionStorage.getItem('me_view') || 'home'; } catch (e) { }
  if (params.get('injected') === '1') start = 'online';
  go(start, params.get('url') ? { text: params.get('url'), analyze: true } : (params.get('injected') ? { captured: true } : {}));
  maybeOnboard();
}
boot();
