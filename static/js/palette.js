// Palette de commandes (Ctrl+K) : tout faire au clavier, coller un lien pour le télécharger.
import { api, state, icon, esc, go, toast, openFolder, saveSettings, extractUrls } from './core.js';
import { THEMES } from './theme.js';
import { downloadUrls } from './actions.js';
import { startTour } from './tour.js';

function commands(q) {
  const list = [];
  const urls = extractUrls(q);
  if (urls.length) {
    list.push({ g: 'Lien', icon: 'download', label: `Télécharger ${urls.length > 1 ? urls.length + ' liens' : 'ce lien'} (préréglage actif)`, run: () => downloadUrls(urls) });
    list.push({ g: 'Lien', icon: 'search', label: 'Analyser et choisir la qualité', run: () => go('home', { text: urls.join('\n'), analyze: true }) });
    list.push({ g: 'Lien', icon: 'music', label: 'Télécharger en MP3', run: () => downloadUrls(urls, { kind: 'audio', container: 'mp3', quality: '320' }) });
    list.push({ g: 'Lien', icon: 'globe', label: 'Ouvrir dans le navigateur intégré', run: () => api('/api/browser/open', { url: urls[0] }) });
  } else if (q.trim().length > 2) {
    list.push({ g: 'Recherche', icon: 'search', label: `Rechercher « ${q.trim()} » sur YouTube`, run: () => go('search', { q: q.trim() }) });
  }
  const views = [['home', 'download', 'Télécharger'], ['queue', 'queue', "File d'attente"], ['online', 'globe', 'Navigateur intégré'], ['search', 'search', 'Rechercher'],
    ['library', 'library', 'Bibliothèque'], ['convert', 'convert', 'Conversion'], ['compress', 'compress', 'Compresseur'], ['subs', 'rss', 'Abonnements'],
    ['import', 'sheet', 'Import en masse'], ['tutorials', 'cap', 'Tutoriels'], ['settings', 'sliders', 'Paramètres']];
  views.forEach(([id, ic, n]) => list.push({ g: 'Aller à', icon: ic, label: n, run: () => go(id) }));
  list.push(
    { g: 'Actions', icon: 'pause', label: 'Mettre tous les téléchargements en pause', run: () => api('/api/downloads/pause-all', {}) },
    { g: 'Actions', icon: 'play', label: 'Reprendre tous les téléchargements', run: () => api('/api/downloads/resume-all', {}) },
    { g: 'Actions', icon: 'trash', label: 'Effacer les téléchargements terminés', run: () => api('/api/downloads/clear', { which: 'finished' }) },
    { g: 'Actions', icon: 'folderOpen', label: 'Ouvrir le dossier de téléchargement', run: () => openFolder() },
    { g: 'Actions', icon: 'rss', label: 'Vérifier tous les abonnements', run: () => api('/api/subs/all/check', {}).then(() => toast('Vérification lancée', 'info')) },
    { g: 'Actions', icon: 'sliders', label: state.settings.mode === 'pro' ? 'Passer en mode Simple' : 'Passer en mode Pro', run: () => saveSettings({ mode: state.settings.mode === 'pro' ? 'simple' : 'pro' }) },
    { g: 'Actions', icon: 'wand', label: 'Lancer la visite guidée', run: () => startTour() },
    { g: 'Actions', icon: 'zap', label: 'Mettre à jour le moteur yt-dlp', run: () => api('/api/engines/update-ytdlp', {}).then(() => toast('Mise à jour du moteur en cours…', 'info')).catch(e => toast(e.message, 'error')) },
    { g: 'Actions', icon: 'retry', label: 'Redémarrer MediaExtract', run: () => api('/api/app/restart', {}) },
    { g: 'Actions', icon: 'power', label: 'Quitter MediaExtract', run: () => api('/api/app/quit', {}) },
  );
  (state.settings.presets || []).forEach(p => list.push({ g: 'Préréglage', icon: p.icon || 'star', label: `Préréglage : ${p.name}`, run: () => saveSettings({ active_preset: p.id }) }));
  THEMES.forEach(t => list.push({ g: 'Thème', icon: 'palette', label: `Thème : ${t.name}`, run: () => saveSettings({ appearance: { theme: t.id } }, true) }));
  if (!q || urls.length) return list;
  const n = q.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const norm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  return list.filter(c => c.g === 'Recherche' || norm(c.label + ' ' + c.g).includes(n) || n.split(' ').every(w => norm(c.label).includes(w)));
}

export function openPalette(initial = '') {
  if (document.querySelector('.palette')) return;
  const wrap = document.createElement('div');
  wrap.className = 'modal-wrap';
  wrap.innerHTML = `<div class="modal palette"><input placeholder="Tapez une commande, collez un lien, ou recherchez…" value="${esc(initial)}"><div class="pal-list"></div></div>`;
  document.body.appendChild(wrap);
  const inp = wrap.querySelector('input'), lst = wrap.querySelector('.pal-list');
  let items = [], sel = 0;
  const close = () => wrap.remove();
  const render = () => {
    items = commands(inp.value);
    sel = Math.min(sel, Math.max(0, items.length - 1));
    let g = '';
    lst.innerHTML = items.map((c, i) => {
      const hd = c.g !== g ? `<div class="pal-grp">${esc(g = c.g)}</div>` : '';
      return hd + `<div class="pal-item ${i === sel ? 'on' : ''}" data-i="${i}">${icon(c.icon, 17)}<span>${esc(c.label)}</span></div>`;
    }).join('') || '<div class="empty small">Aucune commande</div>';
    const on = lst.querySelector('.pal-item.on'); if (on) on.scrollIntoView({ block: 'nearest' });
  };
  const run = (i) => { const c = items[i]; if (c) { close(); c.run(); } };
  inp.oninput = () => { sel = 0; render(); };
  inp.onkeydown = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); render(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, sel - 1); render(); }
    else if (e.key === 'Enter') { e.preventDefault(); run(sel); }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
  };
  lst.onclick = (e) => { const it = e.target.closest('.pal-item'); if (it) run(Number(it.dataset.i)); };
  lst.onmousemove = (e) => { const it = e.target.closest('.pal-item'); if (it && Number(it.dataset.i) !== sel) { sel = Number(it.dataset.i); lst.querySelectorAll('.pal-item').forEach(x => x.classList.toggle('on', Number(x.dataset.i) === sel)); } };
  wrap.addEventListener('mousedown', e => { if (e.target === wrap) close(); });
  render();
  setTimeout(() => inp.focus(), 20);
}
