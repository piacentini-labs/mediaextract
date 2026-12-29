// Vue « Télécharger » : 1. les liens · 2. ce que je veux · 3. ce que j'obtiens (poids, codecs, dossier).
import { api, state, on, icon, esc, toast, go, fmtDur, fmtNum, fmtSize, extractUrls, saveSettings, contextMenu, openFile, reveal, promptBox, confirmBox, ago, debounce } from '../core.js';
import { downloadOne, downloadGroups } from '../actions.js';
import { folderMenu, shortDir } from '../folders.js';
import { V, A, COMPAT, vname, aname, sizeTxt } from '../output.js';

const CONTENT = [['both', 'film', 'Vidéo + son'], ['mute', 'mute', 'Vidéo sans le son'], ['audio', 'music', 'Son seul']];
const LEVELS = [['best', 'Maximale'], ['2160', '4K'], ['1440', '1440p'], ['1080', '1080p'], ['720', '720p'], ['480', '480p'], ['360', '360p']];
const VIDEO_FMTS = [['auto', 'Automatique', 'le plus adapté'], ['mp4', 'MP4', 'téléphone, TV, PC'], ['mkv', 'MKV', 'accepte tout'], ['webm', 'WebM', 'web'], ['mov', 'MOV', 'Apple, montage'], ['avi', 'AVI', 'vieux lecteurs']];
const AUDIO_FMTS = [['mp3', 'MP3', 'lisible partout'], ['original', 'Son d’origine', 'sans aucune perte'], ['m4a', 'M4A', 'Apple, téléphone'], ['flac', 'FLAC', 'sans perte, lourd'], ['wav', 'WAV', 'montage, très lourd'], ['opus', 'Opus', 'petit et bon'], ['ogg', 'OGG', 'libre']];
const RATES = ['auto', '96', '128', '192', '256', '320'];
const GROUP_FMTS = [['', 'Réglages ci-dessous'], ['mp3', 'Musique MP3 320', { kind: 'audio', content: 'audio', container: 'mp3', quality: '320', abr: '320' }], ['orig', 'Son d’origine', { kind: 'audio', content: 'audio', container: 'original', quality: 'best', abr: 'auto' }],
  ['hd', 'Vidéo MP4 1080p', { kind: 'video', content: 'both', container: 'mp4', quality: '1080', vcodec: 'auto', acodec: 'auto' }], ['sd', 'Vidéo MP4 480p', { kind: 'video', content: 'both', container: 'mp4', quality: '480', vcodec: 'auto', acodec: 'auto' }],
  ['max', 'Vidéo qualité maximale', { kind: 'video', content: 'both', container: 'mkv', quality: 'best', vcodec: 'auto', acodec: 'auto' }]];

let C = { content: 'both', quality: '1080', container: 'mp4', vcodec: 'auto', acodec: 'auto', abr: 'auto', lang: '' };
let folder = '';                 // '' = automatique (selon le type)
let cur = null;                  // { url, v, out } : vidéo analysée
let groups = [], active = 0;     // groupes de liens
const meta = new Map();          // lien → { title, thumbnail, aid, size, exact, error }
const extra = { subtitles: false, sponsorblock: false, section: false, schedule: false, split: false, name: '' };
let root, loaded = false, busy = false, seq = 0, results = 0;
const $ = (q) => root.querySelector(q);

const view = {
  id: 'home', title: 'Télécharger', icon: 'download', sub: 'Collez vos liens, choisissez, et voyez ce que vous obtiendrez',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div id="clipBanner"></div>
      <div class="card glass hero">
        <div class="step-hd"><i>1</i><b>Vos liens</b><span class="muted small">un seul, ou 50 d’un coup · YouTube, Facebook, TikTok, Instagram… plus de 1 800 sites</span></div>
        <div class="urlbox" data-tour="urlbox">${icon('link', 20)}
          <textarea id="urlText" rows="1" placeholder="Collez ici (Ctrl+V)" spellcheck="false" aria-label="Liens à télécharger"></textarea>
          <div class="row" style="flex-wrap:nowrap" data-tour="go">
            <button class="btn ghost" id="pasteBtn" title="Coller depuis le presse-papiers">${icon('clipboard', 17)} Coller</button>
            <button class="btn primary" id="analyzeBtn">${icon('search', 16)} Voir</button>
          </div>
        </div>
        <div id="video"></div>
        <div id="groups"></div>
      </div>
      <div id="results"></div>
      <div class="card glass" id="choices" data-tour="presets">
        <div class="step-hd"><i>2</i><b>Ce que vous voulez</b><span class="grow"></span><span class="row" id="presets"></span></div>
        <div id="form"></div>
      </div>
      <div class="ticket glass" id="ticket"></div>
      <div id="dashboard"></div>`;
    const ta = $('#urlText');
    const grow = () => { ta.style.height = 'auto'; ta.style.height = Math.min(160, ta.scrollHeight) + 'px'; };
    ta.addEventListener('input', grow);
    ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); take(); } });
    ta.addEventListener('paste', () => setTimeout(() => { grow(); if (extractUrls(ta.value).length) take(); }, 30));
    $('#pasteBtn').onclick = async () => { try { const t = await navigator.clipboard.readText(); if (t) { ta.value = t; grow(); take(); } } catch (e) { ta.focus(); toast('Utilisez Ctrl+V pour coller', 'info'); } };
    $('#analyzeBtn').onclick = take;
    on('settings', () => { init(); renderPresets(); refresh(); });
    on('state', () => { init(); renderPresets(); renderForm(); refresh(); renderDashboard(); });
    on('clipboard', urls => renderClip(urls));
    on('downloads', debounce(() => { if (state.view === 'home') renderDashboard(); }, 1500));
    init(); renderPresets(); renderForm(); refresh();
  },
  show(p) {
    if (p.text) { $('#urlText').value = p.text; take(); } else if (!cur && !groups.length) setTimeout(() => $('#urlText').focus(), 60);
    renderDashboard();
  },
};
export default view;

function init() {
  const s = state.settings; if (loaded || !s.presets) return;
  loaded = true;
  const last = s.last_choice || {};
  if (last.content) C = Object.assign(C, last); else applyPreset(s.presets.find(p => p.id === s.active_preset) || s.presets[0], true);
}
const remember = debounce(() => saveSettings({ last_choice: C }, true), 900);

// ── 1. Liens ───────────────────────────────────────────────────────────
// « # Nom » ou « # Nom > E:\Dossier » dans le texte collé commence un nouveau groupe.
function parse(text) {
  const out = []; let g = null;
  text.split(/\r?\n/).forEach(l => {
    const h = l.match(/^\s*#+\s*(.+?)\s*(?:>\s*(.+?)\s*)?$/);
    if (h && !extractUrls(l).length) { g = { name: h[1], folder: h[2] || '', urls: [] }; out.push(g); return; }
    extractUrls(l).forEach(u => { if (!g) { g = { name: '', folder: '', urls: [] }; out.push(g); } g.urls.push(u); });
  });
  return out.filter(x => x.urls.length);
}
function take() {
  const ta = $('#urlText'), parsed = parse(ta.value), n = parsed.reduce((a, g) => a + g.urls.length, 0);
  if (!n) { toast('Collez au moins un lien', 'error'); ta.focus(); return; }
  if (n === 1 && !groups.length && !parsed[0].name) { analyze(parsed[0].urls[0]); return; }
  if (cur && !groups.length) { meta.set(cur.url, { ...cur.v, ...(cur.out ? { size: cur.out.plan.size, exact: cur.out.plan.exact } : {}) }); addTo(0, [cur.url]); }
  cur = null; $('#video').innerHTML = ''; $('#results').innerHTML = ''; results = 0;
  parsed.forEach(g => {
    if (g.name) { groups.push({ name: g.name, folder: g.folder, fmt: '', urls: [] }); active = groups.length - 1; }
    addTo(active, g.urls);
  });
  ta.value = ''; ta.dispatchEvent(new Event('input')); ta.placeholder = 'Collez d’autres liens : ils s’ajoutent au groupe sélectionné';
  renderGroups(); renderForm(); refresh();
}
function addTo(i, urls) {
  if (!groups.length) groups.push({ name: 'Groupe 1', folder: '', fmt: '', urls: [] });
  const all = new Set(groups.flatMap(g => g.urls)), g = groups[Math.min(i, groups.length - 1)];
  let dup = 0; urls.forEach(u => { if (all.has(u)) dup++; else { g.urls.push(u); all.add(u); } });
  if (dup) toast(`${dup} lien(s) déjà présent(s), ignoré(s)`, 'info');
}
const count = () => groups.reduce((a, g) => a + g.urls.length, 0);

function renderGroups() {
  const box = $('#groups');
  if (!groups.length) { box.innerHTML = ''; $('#urlText').placeholder = 'Collez ici (Ctrl+V)'; return; }
  const conc = state.settings.max_concurrent || 3;
  box.innerHTML = `<div class="row g-bar"><b>${count()} liens</b><button class="btn sm outline" data-new>${icon('plus', 14)} Nouveau groupe</button><button class="btn sm outline" data-weigh>${icon('chart', 14)} Lire les titres et les poids</button>
      <span class="grow"></span><span class="small muted">Télécharger</span><div class="seg" data-conc>${[[1, 'l’un après l’autre'], [3, '3 à la fois'], [5, '5'], [10, '10']].map(([n, l]) => `<button data-n="${n}" class="${conc === n ? 'on' : ''}">${l}</button>`).join('')}</div>
      <button class="btn sm ghost" data-clear title="Tout enlever">${icon('trash', 14)}</button></div>
    ${groups.map((g, i) => `<section class="grp ${i === active ? 'on' : ''}" data-g="${i}">
      <div class="row grp-hd"><input class="input sm" data-name value="${esc(g.name)}" aria-label="Nom du groupe"><span class="tag">${g.urls.length} lien${g.urls.length > 1 ? 's' : ''}</span>
        <select class="select sm" data-fmt aria-label="Format du groupe">${GROUP_FMTS.map(([v, l]) => `<option value="${v}" ${g.fmt === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
        <button class="folder-pill" data-dir title="${esc(g.folder || 'Selon le type : Vidéos ou Musique')}">${icon(g.folder ? 'folderOpen' : 'folder', 15)}<span class="ellipsis">${esc(g.folder ? shortDir(g.folder) : folder ? shortDir(folder) : isAudio(g) ? 'Automatique : Musique' : 'Automatique : Vidéos')}</span>${icon('chevronDown', 13)}</button>
        <span class="grow"></span>${groups.length > 1 ? `<button class="btn icon sm ghost" data-del title="Supprimer ce groupe">${icon('x', 14)}</button>` : ''}</div>
      <div class="grp-list scroll">${g.urls.map((u, k) => { const m = meta.get(u) || {}; return `<div class="grp-row" data-k="${k}"><span class="tiny muted">${k + 1}</span><span class="ellipsis grow" title="${esc(u)}">${esc(m.title || u)}</span>${m.busy ? '<span class="spin"></span>' : m.error ? `<span class="tag err" title="${esc(m.error)}">illisible</span>` : m.playlist ? `<span class="tag">playlist · ${m.playlist}</span>` : m.size ? `<span class="tiny">${sizeTxt(m.size, m.exact)}</span>` : ''}
        ${groups.length > 1 ? `<button class="btn icon sm ghost" data-mv title="Déplacer vers un autre groupe">${icon('layers', 13)}</button>` : ''}<button class="btn icon sm ghost" data-rm title="Enlever">${icon('x', 13)}</button></div>`; }).join('') || '<div class="small muted" style="padding:10px">Collez des liens : ils arriveront ici.</div>'}</div></section>`).join('')}`;
  box.querySelector('[data-new]').onclick = () => { groups.push({ name: 'Groupe ' + (groups.length + 1), folder: '', fmt: '', urls: [] }); active = groups.length - 1; renderGroups(); $('#urlText').focus(); };
  box.querySelector('[data-weigh]').onclick = weigh;
  box.querySelector('[data-clear]').onclick = async () => { if (count() < 4 || await confirmBox('Enlever tous les liens', `Retirer les ${count()} liens de la liste ?`, { ok: 'Enlever' })) { groups = []; active = 0; renderGroups(); renderForm(); refresh(); } };
  box.querySelectorAll('[data-conc] button').forEach(b => b.onclick = async () => { await saveSettings({ max_concurrent: +b.dataset.n }, true); renderGroups(); });
  box.querySelectorAll('.grp').forEach(s => {
    const i = +s.dataset.g, g = groups[i];
    s.onmousedown = (e) => { if (active !== i) { active = i; box.querySelectorAll('.grp').forEach(x => x.classList.toggle('on', x === s)); } };
    s.querySelector('[data-name]').onchange = e => { g.name = e.target.value.trim() || 'Groupe ' + (i + 1); };
    s.querySelector('[data-fmt]').onchange = e => { g.fmt = e.target.value; renderGroups(); recount(); };
    s.querySelector('[data-dir]').onclick = (e) => folderMenu(e, { kind: isAudio(g) ? 'audio' : 'video', current: g.folder, onPick: p => { g.folder = p; renderGroups(); refresh(); } });
    const del = s.querySelector('[data-del]'); if (del) del.onclick = () => { groups.splice(i, 1); active = Math.max(0, active - 1); renderGroups(); refresh(); };
    s.querySelectorAll('.grp-row').forEach(r => {
      const k = +r.dataset.k;
      r.querySelector('[data-rm]').onclick = () => { g.urls.splice(k, 1); if (!count()) groups = []; renderGroups(); renderForm(); refresh(); };
      const mv = r.querySelector('[data-mv]'); if (mv) mv.onclick = (e) => { const b = e.currentTarget.getBoundingClientRect(); contextMenu(b.left - 120, b.bottom + 4, groups.map((h, j) => ({ icon: 'layers', label: h.name, run: () => { const [u] = g.urls.splice(k, 1); h.urls.push(u); renderGroups(); } })).filter((_, j) => j !== i)); };
    });
  });
}
const groupOpts = (g) => (GROUP_FMTS.find(f => f[0] === g.fmt) || [])[2];
const isAudio = (g) => (groupOpts(g) || C).content === 'audio';

// Titres et poids de tous les liens, 3 à la fois pour ne pas être bloqué par les sites
async function weigh() {
  const list = groups.flatMap(g => g.urls.filter(u => !(meta.get(u) || {}).aid && !(meta.get(u) || {}).playlist));
  const paint = debounce(() => { if (groups.length) { renderGroups(); refresh(); } }, 200);
  const work = async () => {
    for (let u; (u = list.shift());) {
      meta.set(u, { busy: true }); paint();
      try {
        const r = await api('/api/analyze', { url: u }), v = (r.videos || [])[0];
        meta.set(u, r.playlist ? { title: r.playlist.title, playlist: r.playlist.count } : v ? { ...v } : { error: r.error || 'Aucune vidéo trouvée' });
      } catch (e) { meta.set(u, { error: e.message }); }
      paint();
    }
  };
  await Promise.all([work(), work(), work()]);
  recount();
}
const recount = debounce(async () => {
  for (const g of groups) for (const u of g.urls) {
    const m = meta.get(u); if (!m || !m.aid) continue;
    try { const o = await api('/api/plan', { aid: m.aid, choice: groupOpts(g) || C }); m.size = o.plan.size; m.exact = o.plan.exact; } catch (e) { m.aid = null; }
  }
  if (groups.length) { renderGroups(); refresh(); }
}, 250);

// ── Analyse d'un lien ──────────────────────────────────────────────────
async function analyze(url) {
  if (busy) return;
  busy = true; cur = null; results = 0;
  const box = $('#video'); $('#results').innerHTML = '';
  box.innerHTML = `<div class="row vbar"><span class="spin"></span><div class="grow" style="min-width:0"><b>Lecture du lien…</b><div class="tiny muted ellipsis">${esc(url)}</div></div></div>`;
  $('#dashboard').innerHTML = ''; results = 1;
  try {
    const r = await api('/api/analyze', { url });
    const v = (r.videos || [])[0];
    if (r.playlist) { box.innerHTML = ''; renderPlaylist(card(), r); }
    else if (v) { cur = { url, r, v, out: null }; renderVideo(); }
    else if ((r.images || []).length) { box.innerHTML = ''; renderImages(card(), r); }
    else { box.innerHTML = `<div class="vbar">${errorCard(url, r.error || 'Aucun média trouvé sur cette page.')}</div>`; wireCommon(box); }
  } catch (e) { box.innerHTML = `<div class="vbar">${errorCard(url, e.message)}</div>`; wireCommon(box); }
  busy = false; renderForm(); refresh();
}
function card() { const d = document.createElement('div'); d.className = 'card glass'; $('#results').appendChild(d); return d; }

function renderVideo() {
  const { r, v } = cur, box = $('#video');
  box.innerHTML = `<div class="vbar vinfo">
      <div class="thumb">${v.thumbnail ? `<img src="${esc(v.thumbnail)}" referrerpolicy="no-referrer" onerror="this.remove()" alt="">` : icon('film', 34)}${v.duration_str ? `<span class="dur">${esc(v.duration_str)}</span>` : ''}${v.is_live ? '<span class="dur" style="left:6px;right:auto;background:#dc2626">EN DIRECT</span>' : ''}</div>
      <div class="grow" style="min-width:0"><h2>${esc(v.title)}</h2>
        <div class="meta">${v.uploader ? `<span>${icon('user', 14)} ${esc(v.uploader)}</span>` : ''}<span>${icon('globe', 14)} ${esc(r.platform || '')}</span>${v.view_count ? `<span>${icon('eye', 14)} ${fmtNum(v.view_count)} vues</span>` : ''}${(v.chapters || []).length ? `<span>${icon('rows', 14)} ${v.chapters.length} chapitres</span>` : ''}</div>
        <div class="row">${v.thumbnail ? `<button class="btn sm outline" data-thumb>${icon('image', 14)} Enregistrer la miniature</button>` : ''}${r.has_playlist ? `<button class="btn sm outline" data-plshow>${icon('layers', 14)} Voir toute la playlist</button>` : ''}<button class="btn sm ghost" data-x>${icon('x', 14)} Autre lien</button></div></div></div>`;
  const th = box.querySelector('[data-thumb]'); if (th) th.onclick = () => downloadOne(v.thumbnail, { kind: 'image', title: v.title + ' (miniature)' });
  box.querySelector('[data-x]').onclick = reset;
  const pls = box.querySelector('[data-plshow]'); if (pls) pls.onclick = async () => {
    pls.disabled = true; pls.innerHTML = '<span class="spin"></span> Lecture…';
    try { const rr = await api('/api/analyze', { url: r.url, playlist: true }); if (rr.playlist) { cur = null; box.innerHTML = ''; renderPlaylist(card(), rr); renderForm(); refresh(); } else toast(rr.error || 'Playlist introuvable', 'error'); }
    catch (e) { toast(e.message, 'error'); }
  };
}
function reset() { cur = null; results = 0; extra.name = ''; $('#video').innerHTML = ''; $('#results').innerHTML = ''; $('#urlText').value = ''; $('#urlText').dispatchEvent(new Event('input')); $('#urlText').focus(); renderForm(); refresh(); renderDashboard(); }

// ── 2. Choix ───────────────────────────────────────────────────────────
function applyPreset(p, quiet) {
  if (!p) return;
  C = p.kind === 'audio' ? { ...C, content: 'audio', container: p.container, abr: p.quality === 'best' ? 'auto' : String(p.quality) }
    : { ...C, content: 'both', container: p.container, quality: String(p.quality), vcodec: p.vcodec || 'auto', acodec: p.acodec || 'auto', abr: 'auto' };
  if (!quiet) { saveSettings({ active_preset: p.id, last_choice: C }, true); renderPresets(); renderForm(); refresh(); if (groups.length) recount(); }
}
function renderPresets() {
  const s = state.settings; if (!s.presets) return;
  const match = (p) => p.container === C.container && (p.kind === 'audio' ? C.content === 'audio' && (p.quality === 'best' ? 'auto' : String(p.quality)) === C.abr : C.content === 'both' && String(p.quality) === C.quality && (p.vcodec || 'auto') === C.vcodec);
  $('#presets').innerHTML = s.presets.map(p => `<button class="chip ${match(p) ? 'on' : ''}" data-id="${esc(p.id)}" title="${esc(p.desc || '')}">${icon(p.icon || 'star', 14)} ${esc(p.name)}</button>`).join('') + `<button class="btn icon sm ghost" data-manage title="Créer ou modifier ces raccourcis">${icon('edit', 14)}</button>`;
  $('#presets').querySelectorAll('[data-id]').forEach(b => b.onclick = () => applyPreset(s.presets.find(p => p.id === b.dataset.id)));
  $('#presets [data-manage]').onclick = () => go('settings', { tab: 'formats' });
}
function set(patch) { Object.assign(C, patch); remember(); renderPresets(); renderForm(); refresh(); if (groups.length) recount(); }

function renderForm() {
  const o = cur && cur.out, audio = C.content === 'audio', p = o && o.plan;
  const tile = (v, l, sub, onv, attr) => `<button class="qtile ${onv ? 'on' : ''}" data-${attr}="${v}"><b>${l}</b><small>${sub || '&nbsp;'}</small></button>`;
  const opt = (v, l, curv) => `<option value="${v}" ${curv === v ? 'selected' : ''}>${l}</option>`;
  let q = '';
  if (!audio) {
    const top = o && o.tiles[0], wanted = o && C.quality !== 'best' ? String(p.level) : C.quality;
    q = o && o.tiles.length ? tile('best', 'Maximale', top.label, wanted === 'best', 'q') + o.tiles.map(t => tile(t.value, `${esc(t.label)}${t.hdr ? ' <span class="tag accent">HDR</span>' : ''}`, `${sizeTxt(t.size, t.exact)}${t.convert ? ' · conversion' : ''}`, wanted === t.value, 'q')).join('')
      : LEVELS.map(([v, l]) => tile(v, l, v === 'best' ? 'la meilleure du site' : 'au maximum', C.quality === v, 'q')).join('');
  }
  const vlist = Object.entries({ auto: 'Automatique', h264: 'H.264 — lisible partout', h265: 'H.265 — 2× plus léger', vp9: 'VP9 — web', av1: 'AV1 — le plus récent' });
  const alist = Object.entries({ auto: 'Automatique', aac: 'AAC — lisible partout', opus: 'Opus — meilleur à poids égal', mp3: 'MP3' });
  const has = (list, k) => k === 'auto' || !o ? '' : (list || []).includes(k) ? ' ✓ sur le site' : ' · conversion';
  const langs = o ? o.languages : [];
  const rates = (AUDIO_FMTS.some(a => a[0] === C.container) && ['original', 'flac', 'wav'].includes(C.container)) ? '' : `<label class="field"><span>Débit du son</span><select class="select" data-c="abr">${RATES.map(r => opt(r, r === 'auto' ? 'Automatique' : r + ' kb/s', C.abr)).join('')}</select></label>`;
  $('#form').innerHTML = `
    <div class="cseg">${CONTENT.map(([v, i, l]) => `<button class="${C.content === v ? 'on' : ''}" data-content="${v}">${icon(i, 18)} ${l}</button>`).join('')}</div>
    ${audio ? `<div class="flabel">Format du son</div><div class="qgrid">${AUDIO_FMTS.map(([v, l, s]) => tile(v, l, s, C.container === v, 'f')).join('')}</div><div class="fields">${rates}${langField(langs, opt)}</div>`
      : `<div class="flabel">Qualité de l’image</div><div class="qgrid">${q}</div>
        <div class="fields"><label class="field"><span>Format du fichier</span><select class="select" data-c="container">${VIDEO_FMTS.map(([v, l, s]) => opt(v, `${l} — ${s}`, C.container)).join('')}</select></label>
          <label class="field"><span>Codec de l’image</span><select class="select" data-c="vcodec">${vlist.map(([v, l]) => opt(v, l + has(p && p.available_v, v), C.vcodec)).join('')}</select></label>
          ${C.content === 'both' ? `<label class="field"><span>Codec du son</span><select class="select" data-c="acodec">${alist.map(([v, l]) => opt(v, l + has(p && p.available_a, v), C.acodec)).join('')}</select></label>${rates}${langField(langs, opt)}` : ''}</div>`}
    <div class="opts pro">
      <button class="chip ${extra.subtitles ? 'on' : ''}" data-x="subtitles">${icon('cc', 15)} Sous-titres</button>
      <button class="chip ${extra.sponsorblock ? 'on' : ''}" data-x="sponsorblock">${icon('shield', 15)} Enlever les pubs intégrées</button>
      <button class="chip ${extra.section ? 'on' : ''}" data-x="section">${icon('scissors', 15)} Garder un extrait</button>
      <button class="chip ${extra.schedule ? 'on' : ''}" data-x="schedule">${icon('calendar', 15)} Programmer</button>
      ${cur && (cur.v.chapters || []).length ? `<button class="chip ${extra.split ? 'on' : ''}" data-x="split">${icon('rows', 15)} Un fichier par chapitre</button>` : ''}
      ${groups.length ? '' : `<button class="chip ${extra.name ? 'on' : ''}" data-x="name">${icon('edit', 15)} ${extra.name ? esc(extra.name.slice(0, 24)) : 'Renommer'}</button>`}
    </div>
    ${extra.section ? `<div class="section-panel row pro"><label class="row small">Début <input class="input sm" id="secStart" placeholder="0:00" value="${esc(extra.start || '')}" style="width:100px"></label><label class="row small">Fin <input class="input sm" id="secEnd" placeholder="ex. 2:30" value="${esc(extra.end || '')}" style="width:100px"></label><span class="tiny muted">90, 1:30 ou 1:02:15</span></div>` : ''}
    ${extra.schedule ? `<div class="section-panel row pro"><span class="small">Démarrer le</span><input type="datetime-local" class="input sm" id="schedAt" value="${esc(extra.at || '')}" style="width:auto"></div>` : ''}`;
  const f = $('#form');
  f.querySelectorAll('[data-content]').forEach(b => b.onclick = () => {
    const v = b.dataset.content, was = C.content === 'audio', now = v === 'audio';
    set({ content: v, ...(was !== now ? { container: now ? 'mp3' : 'mp4', abr: now ? '320' : 'auto' } : {}) });
  });
  f.querySelectorAll('[data-q]').forEach(b => b.onclick = () => set({ quality: b.dataset.q }));
  f.querySelectorAll('[data-f]').forEach(b => b.onclick = () => set({ container: b.dataset.f }));
  f.querySelectorAll('[data-c]').forEach(s => s.onchange = () => set({ [s.dataset.c]: s.value }));
  f.querySelectorAll('[data-x]').forEach(b => b.onclick = async () => {
    const k = b.dataset.x;
    if (k === 'name') { const v = await promptBox('Nom du fichier', { value: extra.name || (cur ? cur.v.title : ''), placeholder: 'Sans extension' }); if (v === null) return; extra.name = v; }
    else { extra[k] = !extra[k]; if (k === 'schedule' && extra[k] && !extra.at) { const d = new Date(Date.now() + 3600e3); d.setMinutes(0, 0, 0); extra.at = new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16); } }
    renderForm(); refresh();
  });
  const bind = (id, k) => { const i = f.querySelector(id); if (i) i.onchange = () => { extra[k] = i.value.trim(); refresh(); }; };
  bind('#secStart', 'start'); bind('#secEnd', 'end'); bind('#schedAt', 'at');
}
const LANG = { fr: 'Français', en: 'Anglais', es: 'Espagnol', de: 'Allemand', it: 'Italien', pt: 'Portugais', nl: 'Néerlandais', ar: 'Arabe', ja: 'Japonais', hi: 'Hindi', ru: 'Russe', pl: 'Polonais', id: 'Indonésien', ko: 'Coréen', zh: 'Chinois', tr: 'Turc' };
function langField(langs, opt) {
  if (langs.length < 2) return '';
  return `<label class="field"><span>Langue du son</span><select class="select" data-c="lang">${opt('', 'Originale', C.lang)}${langs.map(l => opt(l.code, (LANG[l.code.slice(0, 2).toLowerCase()] || l.code) + (l.original ? ' (originale)' : ' (doublage)'), C.lang)).join('')}</select></label>`;
}

function options(add = {}) {
  const o = { kind: C.content === 'audio' ? 'audio' : 'video', content: C.content, container: C.container, quality: C.content === 'audio' ? (C.abr === 'auto' ? 'best' : C.abr) : C.quality, vcodec: C.vcodec, acodec: C.acodec, abr: C.abr, lang: C.lang };
  if (folder) o.folder = folder;
  if (state.settings.mode === 'pro') {
    if (extra.subtitles) o.subtitles = true;
    if (extra.sponsorblock) o.sponsorblock = true;
    if (extra.split && cur) o.split_chapters = true;
    if (section()) o.section = section();
    if (extra.schedule && extra.at) o.start_at = new Date(extra.at).getTime() / 1000;
    if (extra.name && !groups.length) o.custom_name = extra.name;
  }
  return Object.assign(o, add);
}
const section = () => state.settings.mode === 'pro' && extra.section && (extra.start || extra.end) ? { start: extra.start || '0', end: extra.end || '' } : null;

// ── 3. Ce que vous obtenez ─────────────────────────────────────────────
async function refresh() {
  if (!root || !loaded) return;
  const n = ++seq;
  if (cur) {
    if (!cur.v.aid) { ticket({ direct: true }); return; }
    try {
      const had = cur.out;
      const o = await api('/api/plan', { aid: cur.v.aid, choice: C, section: section(), folder });
      if (n !== seq || !cur) return;
      cur.out = o; const f = document.activeElement; const key = f && f.dataset && f.dataset.c;
      renderForm(); if (key) { const e = $(`[data-c=${key}]`); if (e) e.focus(); }
      ticket(o);
    } catch (e) { if (n === seq) { if (/expirée/.test(e.message)) analyze(cur.url); else toast(e.message, 'error'); } }
  } else ticket(null);
}
function ticket(o) {
  const t = $('#ticket'), k = C.content === 'audio' ? 'audio' : 'video';
  const auto = (state.settings.folder_mode === 'single' && state.settings.download_folder) || (state.settings.folders || {})[k] || (k === 'audio' ? 'Musique' : 'Vidéos');
  const where = folder ? shortDir(folder) : shortDir(auto);
  const dir = `<button class="folder-pill" id="dirBtn" title="${esc(folder || (o && o.folder) || auto)}">${icon(/^[D-Z]:\\?$/i.test(folder) ? 'usb' : 'folder', 15)}<span class="ellipsis">${esc(where)}</span>${icon('chevronDown', 13)}</button>${o && o.free != null ? `<span class="tiny muted">${fmtSize(o.free)} libres</span>` : ''}`;
  let big = '', lines = '', notes = [], can = true, label = 'Télécharger';
  if (o && o.plan) {
    const p = o.plan;
    if (!p.ok) { notes = [p.error]; can = false; big = '—'; } else {
      const how = (a) => ({ copy: '<span class="tag ok">sans conversion</span>', convert: '<span class="tag warn">conversion</span>', check: '<span class="tag">vérifié à la réception</span>' }[a] || '');
      big = sizeTxt(p.size, p.exact);
      if (p.vcodec !== 'none') lines += `<div><dt>Image</dt><dd>${p.w ? `${p.w} × ${p.h}` : esc(p.label)}${p.fps ? ` · ${Math.round(p.fps)} i/s` : ''} · <b>${esc(vname(p.vcodec))}</b>${p.hdr ? ' · HDR' : ''} ${how(p.v_action)}</dd></div>`;
      lines += `<div><dt>Son</dt><dd>${p.acodec === 'none' ? 'aucun' : `<b>${esc(aname(p.acodec))}</b>${p.a_kbps ? ` · ${p.a_kbps} kb/s` : ''} ${how(p.a_action)}`}</dd></div>`;
      const [cls, txt] = COMPAT[p.compat];
      lines += `<div><dt>Fichier</dt><dd><b>${esc(p.container.toUpperCase())}</b>${p.duration ? ' · ' + fmtDur(p.duration) : ''} <span class="tag ${cls}">${txt}</span></dd></div>`;
      notes = [...p.warnings.map(x => ['w', x]), ...p.notes.map(x => ['n', x])];
    }
  } else if (o && o.direct) { big = 'Lien direct'; lines = '<div><dt>Fichier</dt><dd>Fichier vidéo direct : ses codecs seront lus à la réception.</dd></div>'; }
  else {
    const n = count(), known = groups.flatMap(g => g.urls).map(u => meta.get(u)).filter(m => m && m.size), sum = known.reduce((a, m) => a + m.size, 0);
    can = !!n; label = n ? `Télécharger les ${n} liens` : 'Télécharger';
    big = !n ? '…' : known.length ? sizeTxt(sum, known.length === n && known.every(m => m.exact)) : 'à calculer';
    const what = C.content === 'audio' ? `${AUDIO_FMTS.find(f => f[0] === C.container)?.[1] || C.container.toUpperCase()}${C.abr !== 'auto' && !['original', 'flac', 'wav'].includes(C.container) ? ` · ${C.abr} kb/s` : ''}`
      : `${C.container === 'auto' ? 'Format automatique' : C.container.toUpperCase()} · ${(LEVELS.find(l => l[0] === C.quality) || [0, C.quality + 'p'])[1]}${C.vcodec !== 'auto' ? ' · ' + V[C.vcodec] : ''}${C.content === 'mute' ? ' · sans son' : C.acodec !== 'auto' ? ' + ' + A[C.acodec] : ''}`;
    lines = `<div><dt>Fichier</dt><dd><b>${esc(what)}</b></dd></div>`;
    lines += n ? `<div><dt>Liens</dt><dd>${n} en ${groups.length} groupe${groups.length > 1 ? 's' : ''}${known.length ? ` · poids connu pour ${known.length}` : ' · « Lire les titres et les poids » donne le total'}</dd></div>` : `<div><dt>Poids</dt><dd>calculé dès que vous collez un lien</dd></div>`;
    if (results && !cur && !n) { t.classList.add('hidden'); return; }
  }
  t.classList.remove('hidden');
  t.innerHTML = `<div class="tk-size"><small>${icon('download', 13)} À la sortie</small><b>${big}</b></div><dl class="tk-lines">${lines}</dl>
    <div class="tk-go"><div class="row">${dir}</div><button class="btn primary lg" id="goBtn" ${can ? '' : 'disabled'}>${icon('download', 18)} ${label}</button></div>
    ${notes.length ? `<div class="tk-notes">${notes.map(x => `<div class="${x[0] === 'n' ? '' : 'w'}">${icon('info', 14)} ${esc(Array.isArray(x) ? x[1] : x)}</div>`).join('')}</div>` : ''}`;
  $('#dirBtn').onclick = (e) => folderMenu(e, { kind: k, current: folder, onPick: p => { folder = p; if (groups.length) renderGroups(); refresh(); } });
  $('#goBtn').onclick = start;
}
async function start() {
  if (cur) {
    const v = cur.v, r = await downloadOne(v.url, options({ title: v.title, thumbnail: v.thumbnail, uploader: v.uploader, duration: v.duration }));
    if (r) reset();
    return;
  }
  const list = groups.filter(g => g.urls.length).map(g => ({ name: g.name, urls: g.urls, folder: g.folder || folder, options: groupOpts(g) || {} }));
  if (await downloadGroups(list, options())) { groups = []; active = 0; renderGroups(); renderForm(); refresh(); renderDashboard(); }
}

function errorCard(url, msg) {
  return `<div class="row" style="align-items:flex-start"><div class="ji" style="width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;background:rgba(239,68,68,.15);color:var(--err)">${icon('x', 20)}</div>
    <div class="grow"><b>Impossible d’analyser ce lien</b><div class="tiny muted ellipsis">${esc(url)}</div><div class="dq-err" style="margin-top:8px">${esc(msg)}</div>
    <div class="row" style="margin-top:10px"><button class="btn sm outline" data-browse="${esc(url)}">${icon('globe', 14)} Ouvrir dans le navigateur intégré</button><button class="btn sm ghost" data-force="${esc(url)}">${icon('download', 14)} Essayer quand même</button></div></div></div>`;
}

function wireCommon(slot) {
  slot.querySelectorAll('[data-browse]').forEach(b => b.onclick = () => api('/api/browser/open', { url: b.dataset.browse }).then(() => toast('Page ouverte dans le navigateur intégré', 'success')));
  slot.querySelectorAll('[data-force]').forEach(b => b.onclick = () => downloadOne(b.dataset.force, options()));
}

function renderPlaylist(slot, r) {
  const pl = r.playlist;
  const sel = new Set(pl.entries.map((_, i) => i));
  const total = pl.entries.reduce((a, e) => a + (e.duration || 0), 0);
  slot.innerHTML = `
    <div class="card-hd"><div class="ji" style="width:46px;height:46px;border-radius:14px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,var(--accent),var(--accent-2));color:#fff">${icon('layers', 22)}</div>
      <div class="grow"><div class="card-title">${esc(pl.title)}</div><div class="card-sub">${pl.count} vidéo(s)${total ? ' · ' + fmtDur(total) + ' au total' : ''} · ${esc(r.platform || '')}</div></div></div>
    <div class="row" style="margin-bottom:10px">
      <label class="row small" style="cursor:pointer"><input type="checkbox" data-all checked style="accent-color:var(--accent);width:17px;height:17px"> Tout sélectionner</label>
      <input class="input sm" data-filter placeholder="Filtrer par titre…" style="max-width:240px">
      <span class="right small muted" data-cnt></span>
    </div>
    <div class="pl-list scroll">${pl.entries.map((e, i) => `<label class="pl-row" data-i="${i}"><input type="checkbox" checked data-i="${i}"><span class="tiny muted" style="width:28px">${i + 1}</span>
      <div class="thumb">${e.thumbnail ? `<img src="${esc(e.thumbnail)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : icon('film', 18)}</div>
      <div class="grow"><div class="small bold ellipsis">${esc(e.title)}</div><div class="tiny muted">${esc(e.uploader || '')}</div></div><span class="tiny muted">${esc(e.duration_str || '')}</span></label>`).join('')}</div>
    <div class="row" style="margin-top:14px">
      <button class="btn primary lg" data-dl>${icon('download', 17)} Télécharger la sélection</button>
      <button class="btn outline" data-sub title="Suivre cette playlist / chaîne et télécharger automatiquement les nouveautés">${icon('rss', 16)} S’abonner</button>
    </div>`;
  const cnt = () => { slot.querySelector('[data-cnt]').textContent = `${sel.size} / ${pl.count} sélectionnée(s)`; slot.querySelector('[data-dl]').innerHTML = `${icon('download', 17)} Télécharger ${sel.size} vidéo(s)`; };
  slot.querySelectorAll('.pl-row input').forEach(cb => cb.onchange = () => { cb.checked ? sel.add(+cb.dataset.i) : sel.delete(+cb.dataset.i); cnt(); });
  slot.querySelector('[data-all]').onchange = e => { slot.querySelectorAll('.pl-row').forEach(row => { if (row.style.display === 'none') return; const cb = row.querySelector('input'); cb.checked = e.target.checked; e.target.checked ? sel.add(+cb.dataset.i) : sel.delete(+cb.dataset.i); }); cnt(); };
  slot.querySelector('[data-filter]').oninput = e => { const q = e.target.value.toLowerCase(); slot.querySelectorAll('.pl-row').forEach(row => { row.style.display = pl.entries[+row.dataset.i].title.toLowerCase().includes(q) ? '' : 'none'; }); };
  const go_ = (extra) => {
    if (!sel.size) { toast('Sélectionnez au moins une vidéo', 'error'); return; }
    if (sel.size === pl.count) { downloadOne(pl.url, options(Object.assign({ playlist: true }, extra))); return; }
    downloadOne(pl.url, options(Object.assign({ playlist: true, indices: [...sel].map(i => i + 1) }, extra)));
  };
  slot.querySelector('[data-dl]').onclick = () => go_({});
  slot.querySelector('[data-sub]').onclick = () => go('subs', { url: pl.url });
  cnt();
}

function renderImages(slot, r) {
  const imgs = r.images;
  const sel = new Set();
  slot.innerHTML = `<div class="card-hd"><div class="grow"><div class="card-title">${icon('image', 18)} ${imgs.length} image(s) sur la page</div><div class="card-sub">${esc(r.page_title || r.url)}</div></div>
    <button class="btn outline" data-sel>Tout sélectionner</button><button class="btn primary" data-dl>${icon('download', 16)} Télécharger</button></div>
    <div class="cards" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))">${imgs.map((im, i) => `<div class="mcard glass" data-i="${i}"><input type="checkbox" class="sel" data-i="${i}"><div class="thumb"><img src="${esc(im.url)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.closest('.mcard').style.display='none'"></div><div class="mc-b"><div class="tiny muted ellipsis">${esc(im.alt || im.url.split('/').pop())}</div></div></div>`).join('')}</div>`;
  slot.querySelectorAll('.sel').forEach(cb => cb.onchange = () => { cb.checked ? sel.add(+cb.dataset.i) : sel.delete(+cb.dataset.i); cb.closest('.mcard').classList.toggle('selected', cb.checked); });
  slot.querySelector('[data-sel]').onclick = () => slot.querySelectorAll('.sel').forEach(cb => { if (!cb.checked) { cb.checked = true; cb.onchange(); } });
  slot.querySelector('[data-dl]').onclick = async () => {
    const list = sel.size ? [...sel].map(i => imgs[i]) : imgs;
    for (const im of list) await api('/api/download', { url: im.url, kind: 'image', title: im.alt || 'image' });
    toast(`${list.length} image(s) ajoutée(s) à la file`, 'success');
  };
}

// ── Presse-papiers ─────────────────────────────────────────────────────
function renderClip(urls) {
  const box = root.querySelector('#clipBanner');
  if (!urls || !urls.length) { box.innerHTML = ''; return; }
  box.innerHTML = `<div class="banner"><div class="bi">${icon('clipboard', 18)}</div><div class="grow" style="min-width:0"><b>${urls.length > 1 ? urls.length + ' liens copiés' : 'Lien copié détecté'}</b><div class="small muted ellipsis">${esc(urls.join(' · '))}</div></div>
    <button class="btn primary" data-a="dl">${icon('download', 15)} Télécharger</button><button class="btn outline" data-a="an">${icon('search', 15)} Voir</button><button class="btn icon ghost" data-a="x">${icon('x', 15)}</button></div>`;
  box.querySelector('[data-a=dl]').onclick = () => { downloadGroups([{ name: 'Presse-papiers', urls, folder }], options()); box.innerHTML = ''; };
  box.querySelector('[data-a=an]').onclick = () => { root.querySelector('#urlText').value = urls.join('\n'); box.innerHTML = ''; take(); };
  box.querySelector('[data-a=x]').onclick = () => { box.innerHTML = ''; };
}

// ── Tableau de bord ────────────────────────────────────────────────────
async function renderDashboard() {
  if (!root) return;
  if (results || groups.length) { root.querySelector('#dashboard').innerHTML = ''; return; }
  const box = root.querySelector('#dashboard');
  const recent = [...state.downloads.values()].filter(d => d.status === 'done').sort((a, b) => (b.finished || 0) - (a.finished || 0)).slice(0, 8);
  box.innerHTML = `
    <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Récemment téléchargés</div><div class="card-sub">Cliquez pour lire · clic droit pour plus d’actions</div></div><button class="btn sm ghost" data-lib>${icon('library', 15)} Bibliothèque</button></div>
      ${recent.length ? `<div class="recent-grid">${recent.map(d => `<div class="rcard" data-id="${d.id}"><div class="thumb">${d.thumbnail ? `<img src="${esc(d.thumbnail)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : icon(d.kind === 'audio' ? 'music' : 'film', 28)}${d.duration ? `<span class="dur">${fmtDur(d.duration)}</span>` : ''}</div><div class="rc-b"><div class="rc-t">${esc(d.title)}</div><div class="tiny muted">${esc(d.platform || '')} · ${ago(d.finished)}</div></div></div>`).join('')}</div>`
        : `<div class="empty"><div class="ico">${icon('sparkles', 30)}</div><h3>Prêt pour votre premier téléchargement</h3><div class="small">Copiez un lien YouTube puis appuyez sur <kbd>Ctrl</kbd>+<kbd>V</kbd> n’importe où dans la fenêtre.</div><button class="btn outline" data-tuto>${icon('cap', 15)} Voir les tutoriels</button></div>`}
    </div>`;
  const lib = box.querySelector('[data-lib]'); if (lib) lib.onclick = () => go('library');
  const tu = box.querySelector('[data-tuto]'); if (tu) tu.onclick = () => go('tutorials');
  box.querySelectorAll('.rcard').forEach(c => {
    const d = state.downloads.get(c.dataset.id);
    c.onclick = () => d.filepaths && d.filepaths[0] && openFile(d.filepaths[0]);
    c.oncontextmenu = (e) => { e.preventDefault(); contextMenu(e.clientX, e.clientY, [
      { icon: 'play', label: 'Lire', run: () => openFile(d.filepaths[0]) },
      { icon: 'folder', label: 'Afficher dans le dossier', run: () => reveal(d.filepaths[0]) },
      { icon: 'convert', label: 'Convertir…', run: () => go('convert', { paths: d.filepaths }) },
      { icon: 'compress', label: 'Compresser…', run: () => go('compress', { paths: d.filepaths }) },
      { icon: 'external', label: 'Ouvrir la page d’origine', run: () => api('/api/browser/open', { url: d.url }) }]); };
  });
}
