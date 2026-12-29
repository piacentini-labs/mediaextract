// Vue « File d'attente » : suivi en direct de chaque téléchargement.
import { api, state, on, icon, esc, toast, go, fmtDur, ago, confirmBox, modal, openFile, reveal, openFolder, contextMenu, saveSettings } from '../core.js';
import { dlAction } from '../actions.js';
import { resultLine, planLabel } from '../output.js';
import { shortDir } from '../folders.js';

let root, filter = 'all', query = '', redraw;
const STATUS = {
  queued: ['En attente', 'tag'], waiting: ['Programmé', 'tag warn'], starting: ['Démarrage', 'tag accent'], downloading: ['Téléchargement', 'tag accent'],
  processing: ['Finalisation', 'tag accent'], paused: ['En pause', 'tag warn'], done: ['Terminé', 'tag ok'], error: ['Erreur', 'tag err'], cancelled: ['Annulé', 'tag'],
};
const isActive = d => ['queued', 'waiting', 'starting', 'downloading', 'processing'].includes(d.status);

const view = {
  id: 'queue', title: "File d'attente", icon: 'queue', sub: 'Progression en direct · taille, vitesse et temps restant',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="sumcards" id="qSum"></div>
      <div class="card glass tight">
        <div class="row">
          <div class="seg" id="qFilter">
            <button data-f="all" class="on">Tous</button><button data-f="active">En cours</button><button data-f="done">Terminés</button><button data-f="error">Erreurs</button>
          </div>
          <input class="input sm" id="qSearch" placeholder="Rechercher…" style="max-width:220px">
          <span class="grow"></span>
          <label class="row small muted" title="Téléchargements simultanés">${icon('layers', 15)}<select class="select sm" id="qConc" style="width:auto">${[1, 2, 3, 4, 5, 6, 8, 10].map(n => `<option value="${n}">${n === 1 ? "l’un après l’autre" : n + ' à la fois'}</option>`).join('')}</select></label>
          <button class="btn sm outline" id="qPauseAll">${icon('pause', 14)} Tout suspendre</button>
          <button class="btn sm outline" id="qResumeAll">${icon('play', 14)} Tout reprendre</button>
          <button class="btn sm ghost" id="qMore">${icon('more', 16)}</button>
        </div>
      </div>
      <div id="qList"></div>`;
    el.querySelectorAll('#qFilter button').forEach(b => b.onclick = () => { filter = b.dataset.f; el.querySelectorAll('#qFilter button').forEach(x => x.classList.toggle('on', x === b)); render(); });
    el.querySelector('#qSearch').oninput = e => { query = e.target.value.toLowerCase(); render(); };
    el.querySelector('#qConc').onchange = e => saveSettings({ max_concurrent: Number(e.target.value) });
    el.querySelector('#qPauseAll').onclick = () => api('/api/downloads/pause-all', {}).then(() => toast('Téléchargements suspendus', 'info'));
    el.querySelector('#qResumeAll').onclick = () => api('/api/downloads/resume-all', {}).then(() => toast('Reprise des téléchargements', 'success'));
    el.querySelector('#qMore').onclick = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      contextMenu(r.left - 180, r.bottom + 6, [
        { icon: 'check', label: 'Effacer les terminés', run: () => clear('finished') },
        { icon: 'x', label: 'Effacer les erreurs et annulés', run: () => clear('errors') },
        { icon: 'retry', label: 'Réessayer toutes les erreurs', run: retryAll },
        '-',
        { icon: 'folderOpen', label: 'Ouvrir le dossier', run: () => openFolder() },
        '-',
        { icon: 'trash', label: 'Vider tout l’historique…', danger: true, run: () => clear('all') },
      ]);
    };
    // Avec 50 liens, les changements d'état arrivent en rafale : un seul redessin par lot
    on('downloads', d => { if (state.view === 'queue') patch(d); });
    on('state', () => { syncConc(); if (state.view === 'queue') render(); });
    on('settings', syncConc);
  },
  show() { syncConc(); render(); },
};
export default view;

function syncConc() { if (root) root.querySelector('#qConc').value = String(state.settings.max_concurrent || 3); }

async function clear(which) {
  const labels = { finished: 'les téléchargements terminés', errors: 'les erreurs et annulations', all: 'tout l’historique (les fichiers restent sur le disque)' };
  if (which === 'all') { const c = await confirmBox('Vider l’historique', `Effacer ${labels.all} ?`, { ok: 'Vider', danger: true }); if (!c) return; }
  const r = await api('/api/downloads/clear', { which });
  toast(`${r.cleared} élément(s) effacé(s)`, 'success');
}
async function retryAll() {
  const errs = [...state.downloads.values()].filter(d => d.status === 'error');
  for (const d of errs) await dlAction(d.id, 'retry');
  toast(`${errs.length} nouvel(s) essai(s) lancé(s)`, 'info');
}

function list() {
  let items = [...state.downloads.values()];
  if (filter === 'active') items = items.filter(d => isActive(d) || d.status === 'paused');
  if (filter === 'done') items = items.filter(d => d.status === 'done');
  if (filter === 'error') items = items.filter(d => d.status === 'error' || d.status === 'cancelled');
  if (query) items = items.filter(d => (d.title + ' ' + d.url + ' ' + (d.uploader || '') + ' ' + (d.group || '')).toLowerCase().includes(query));
  const rank = d => isActive(d) ? (d.status === 'queued' || d.status === 'waiting' ? 1 : 0) : d.status === 'paused' ? 2 : 3;
  const order = [...state.downloads.keys()];
  return items.sort((a, b) => rank(a) - rank(b) || (rank(a) === 3 ? (b.finished || 0) - (a.finished || 0) : order.indexOf(a.id) - order.indexOf(b.id)));
}

function summary() {
  const s = state.summary || {};
  const all = [...state.downloads.values()];
  const cards = [['download', s.active || 0, 'En cours'], ['clock', s.queued || 0, 'En attente'], ['check', s.done || 0, 'Terminés'], ['x', s.errors || 0, 'Erreurs'], ['zap', s.speed || '—', 'Vitesse totale']];
  root.querySelector('#qSum').innerHTML = cards.map(([i, v, l]) => `<div class="stat glass"><div class="si">${icon(i, 18)}</div><div class="sl">${l}</div><div class="sv">${esc(String(v))}</div></div>`).join('');
  return all.length;
}

function itemHtml(d) {
  const [lbl, cls] = STATUS[d.status] || [d.status, 'tag'];
  const active = ['starting', 'downloading', 'processing'].includes(d.status);
  const pcls = d.status === 'done' ? 'done' : d.status === 'error' ? 'err' : ((d.status === 'processing' && !d.conv) || (active && !d.total)) ? 'indet' : (active ? '' : 'idle');
  const fmt = d.kind === 'audio' ? `${(d.container || '').toUpperCase()} ${d.quality && d.quality !== 'best' ? d.quality + 'k' : ''}` : d.kind === 'image' ? 'Image' : `${(d.container || '').toUpperCase()} ${d.quality === 'best' ? 'max' : d.quality + 'p'}`;
  const r = d.result, p = d.plan;
  const out = r ? resultLine(r, d) : p ? `<span class="tag">prévu : ${esc(planLabel(p))}</span>` : '';
  const thumb = d.thumbnail ? `<img src="${esc(d.thumbnail)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : icon(d.kind === 'audio' ? 'music' : d.kind === 'image' ? 'image' : 'film', 26);
  const acts = [];
  if (active || d.status === 'queued' || d.status === 'waiting') acts.push(['pause', 'pause', 'Suspendre']);
  if (d.status === 'paused') acts.push(['resume', 'play', 'Reprendre']);
  if (d.status === 'error' || d.status === 'cancelled') acts.push(['retry', 'retry', 'Réessayer']);
  if (d.status === 'queued') acts.push(['top', 'up', 'Passer en premier']);
  if (d.status === 'done' && (d.filepaths || []).length) { acts.push(['open', 'play', 'Lire / ouvrir']); acts.push(['reveal', 'folderOpen', 'Afficher le fichier dans son dossier']); }
  if (isActive(d) || d.status === 'paused') acts.push(['cancel', 'x', 'Annuler']);
  else acts.push(['remove', 'trash', 'Retirer de la liste']);
  return `<div class="dq-item glass" id="dq-${d.id}" data-id="${d.id}" data-thumb="${esc(d.thumbnail || '')}" ${p ? 'data-plan="1"' : ''}>
    <div class="thumb">${thumb}${d.duration ? `<span class="dur">${fmtDur(d.duration)}</span>` : ''}</div>
    <div class="dq-body">
      <div class="row" style="flex-wrap:nowrap;gap:8px"><span class="dq-title ellipsis grow" title="${esc(d.title)}">${esc(d.title)}</span><span class="${cls}" data-k="status">${lbl}</span></div>
      <div class="dq-line"><span>${icon('globe', 13)} ${esc(d.platform || '')}</span>${d.uploader ? `<span>${icon('user', 13)} ${esc(d.uploader)}</span>` : ''}${out || `<span class="tag">${esc(fmt.trim())}</span>`}<span class="tag" title="${esc(d.folder || '')}">${icon('folder', 12)} ${esc(shortDir(d.folder))}</span>${d.group ? `<span class="tag accent" title="Playlist">${icon('layers', 12)} ${esc(d.group)}</span>` : ''}${d.section ? `<span class="tag">${icon('scissors', 12)} extrait</span>` : ''}${d.source === 'browser' ? `<span class="tag">depuis le navigateur</span>` : d.source === 'clipboard' ? '<span class="tag">presse-papiers</span>' : d.source === 'subscription' ? '<span class="tag">abonnement</span>' : ''}${d.status === 'waiting' && d.start_at ? `<span class="tag warn">${icon('calendar', 12)} ${new Date(d.start_at * 1000).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })}</span>` : ''}</div>
      <div class="progress ${pcls}"><i data-k="bar" style="width:${d.status === 'done' ? 100 : d.progress || 0}%"></i></div>
      <div class="dq-stats"><span class="pct" data-k="pct">${d.status === 'done' ? '100 %' : (d.progress || 0).toFixed(1).replace('.', ',') + ' %'}</span><span data-k="size">${esc(d.size_str || '')}</span><span data-k="speed">${esc(d.speed || '')}</span><span data-k="eta">${d.eta ? 'reste ' + esc(d.eta) : ''}</span><span class="muted grow ellipsis" data-k="phase" style="text-align:right">${esc(d.status === 'done' ? (d.finished ? ago(d.finished) : '') : d.phase || '')}</span></div>
      ${d.error ? `<div class="dq-err">${esc(d.error)}</div>` : ''}${d.warning ? `<div class="tiny" style="color:var(--warn)">${esc(d.warning)}</div>` : ''}
    </div>
    <div class="dq-acts">${acts.map(([a, i, t]) => `<button class="btn icon sm ghost" data-a="${a}" title="${t}">${icon(i, 16)}</button>`).join('')}<button class="btn icon sm ghost" data-a="menu" title="Plus">${icon('more', 16)}</button></div>
  </div>`;
}

function render() {
  if (!root) return;
  const n = summary();
  const items = list();
  const box = root.querySelector('#qList');
  if (!items.length) {
    box.innerHTML = `<div class="empty glass card"><div class="ico">${icon('queue', 30)}</div><h3>${n ? 'Rien dans ce filtre' : 'La file est vide'}</h3><div class="small">Collez un lien dans « Télécharger », ou utilisez le bouton MediaExtract directement dans YouTube via le Navigateur intégré.</div><button class="btn primary" data-go>${icon('download', 15)} Télécharger quelque chose</button></div>`;
    box.querySelector('[data-go]').onclick = () => go('home');
    return;
  }
  box.innerHTML = items.slice(0, 200).map(itemHtml).join('') + (items.length > 200 ? `<div class="help">${icon('info', 16)} 200 éléments affichés sur ${items.length}. Utilisez les filtres ou la recherche pour voir les autres.</div>` : '');
  wire(box);
}

function wire(box) {
  box.querySelectorAll('.dq-item').forEach(row => {
    row.querySelectorAll('[data-a]').forEach(b => b.onclick = (e) => act(row.dataset.id, b.dataset.a, e));
    row.oncontextmenu = (e) => { e.preventDefault(); act(row.dataset.id, 'menu', e); };
    row.ondblclick = () => act(row.dataset.id, 'open');
  });
}

async function act(id, a, e) {
  const d = state.downloads.get(id); if (!d) return;
  const f = (d.filepaths || [])[0];
  if (a === 'open') { if (f) openFile(f); return; }
  if (a === 'reveal') { if (f) reveal(f); return; }
  if (a === 'log') { showLog(d); return; }
  if (a === 'menu') {
    const items = [];
    if (f) items.push({ icon: 'play', label: 'Lire / ouvrir', run: () => openFile(f) }, { icon: 'folderOpen', label: 'Afficher dans le dossier', run: () => reveal(f) }, { icon: 'copy', label: 'Copier l’emplacement', run: () => navigator.clipboard.writeText(f).then(() => toast('Emplacement copié', 'success')) },
      { icon: 'convert', label: 'Convertir…', run: () => go('convert', { paths: d.filepaths }) }, { icon: 'compress', label: 'Compresser…', run: () => go('compress', { paths: d.filepaths }) }, '-');
    items.push({ icon: 'copy', label: 'Copier le lien', run: () => navigator.clipboard.writeText(d.url).then(() => toast('Lien copié', 'success')) },
      { icon: 'external', label: 'Ouvrir la page d’origine', run: () => api('/api/browser/open', { url: d.url }) },
      { icon: 'retry', label: 'Télécharger à nouveau', run: () => dlAction(id, 'retry') },
      { icon: 'info', label: 'Journal détaillé', run: () => showLog(d) }, '-');
    if (f) items.push({ icon: 'trash', label: 'Retirer et mettre le fichier à la corbeille', danger: true, run: () => removeWithFile(id) });
    items.push({ icon: 'x', label: 'Retirer de la liste', run: () => dlAction(id, 'remove') });
    contextMenu(e.clientX, e.clientY, items);
    return;
  }
  await dlAction(id, a);
}

async function removeWithFile(id) {
  const c = await confirmBox('Supprimer le fichier', 'Le fichier sera placé dans la Corbeille de Windows (récupérable).', { ok: 'Mettre à la corbeille', danger: true });
  if (c) { await dlAction(id, 'remove', { delete_file: true }); toast('Fichier envoyé à la corbeille', 'success'); }
}

function showLog(d) {
  modal({ title: 'Journal — ' + d.title, icon: 'info', size: 'wide',
    body: `<dl class="kv" style="margin-bottom:14px"><dt>Lien</dt><dd>${esc(d.url)}</dd><dt>Dossier</dt><dd>${esc(d.folder || '')}</dd>${(d.filepaths || []).map(f => `<dt>Fichier</dt><dd>${esc(f)}</dd>`).join('')}<dt>Statut</dt><dd>${esc(d.status)} — ${esc(d.phase || '')}</dd></dl>
      ${d.error ? `<div class="dq-err" style="max-height:none;margin-bottom:10px">${esc(d.error)}</div>` : ''}<div class="logbox">${esc((d.log || []).join('\n') || 'Aucun message.')}</div>`,
    footer: `<button class="btn primary" data-close>Fermer</button>` });
}

// Mise à jour ciblée (sans tout redessiner) pour une animation fluide
function patch(d) {
  summary();
  let needFull = false;
  (d.items || []).forEach(it => {
    const row = root.querySelector('#dq-' + it.id);
    if (!row) { needFull = true; return; }
    if (it.plan && !row.dataset.plan && !it.result) { needFull = true; return; }
    const st = row.querySelector('[data-k=status]');
    if (st && st.textContent !== (STATUS[it.status] || [it.status])[0]) { needFull = true; return; }
    if (it.error && !row.querySelector('.dq-err')) { needFull = true; return; }
    const set = (k, v) => { const e = row.querySelector(`[data-k=${k}]`); if (e && e.textContent !== v) e.textContent = v; };
    const bar = row.querySelector('[data-k=bar]'); if (bar) bar.style.width = (it.progress || 0) + '%';
    const prog = row.querySelector('.progress');
    if (prog) prog.className = 'progress ' + (((it.status === 'processing' && !it.conv) || !it.total) ? 'indet' : '');
    set('pct', (it.progress || 0).toFixed(1).replace('.', ',') + ' %');
    set('size', it.size_str || ''); set('speed', it.speed || ''); set('eta', it.eta ? 'reste ' + it.eta : ''); set('phase', it.phase || '');
    const t = row.querySelector('.dq-title'); if (t && t.textContent !== it.title) t.textContent = it.title;
    if (it.thumbnail && row.dataset.thumb !== it.thumbnail) needFull = true;
  });
  if ((d.removed || []).length) needFull = true;
  if (needFull) { clearTimeout(redraw); redraw = setTimeout(render, 150); }
}
