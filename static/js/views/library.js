// Vue « Bibliothèque » : tous les fichiers, vignettes, lecteur intégré, actions groupées.
import { api, state, on, icon, esc, toast, go, ago, mediaUrl, thumbUrl, modal, confirmBox, promptBox, contextMenu, openFile, reveal, openFolder, saveSettings } from '../core.js';
import { folderShortcuts } from '../folders.js';

let root, files = [], kind = 'all', sort = 'date', q = '', layout = 'grid', sel = new Set(), folder = '';

const view = {
  id: 'library', title: 'Bibliothèque', icon: 'library', sub: 'Vos fichiers téléchargés, avec lecteur intégré',
  mount(el) {
    root = el;
    try { layout = localStorage.getItem('me_lib_layout') || 'grid'; } catch (e) { }
    el.innerHTML = `
      <div class="card glass tight">
        <div class="row">
          <div class="seg" id="lKind"><button data-k="all" class="on">Tout</button><button data-k="video">${icon('film', 14)} Vidéos</button><button data-k="audio">${icon('music', 14)} Audio</button><button data-k="image">${icon('image', 14)} Images</button></div>
          <input class="input sm" id="lQ" placeholder="Rechercher un fichier…" style="max-width:240px">
          <select class="select sm" id="lSort" style="width:auto"><option value="date">Plus récents</option><option value="name">Nom</option><option value="size">Taille</option></select>
          <span class="grow"></span>
          <div class="seg" id="lLayout"><button data-l="grid" title="Vignettes">${icon('grid', 14)}</button><button data-l="list" title="Liste">${icon('rows', 14)}</button></div>
          <button class="btn sm ghost" id="lRefresh" title="Actualiser">${icon('retry', 15)}</button>
          <button class="btn sm outline" id="lFolder">${icon('folderOpen', 14)} Ouvrir un dossier</button>
        </div>
        <div class="row small muted" style="margin-top:10px"><span id="lInfo"></span><span class="grow"></span>
          <span id="lSelBar" class="row hidden"><b id="lSelN"></b><button class="btn sm outline" id="lConv">${icon('convert', 14)} Convertir</button><button class="btn sm outline" id="lComp">${icon('compress', 14)} Compresser</button><button class="btn sm danger" id="lDel">${icon('trash', 14)} Corbeille</button><button class="btn sm ghost" id="lClr">${icon('x', 14)}</button></span></div>
      </div>
      <div id="lBox"></div>`;
    el.querySelectorAll('#lKind button').forEach(b => b.onclick = () => { kind = b.dataset.k; el.querySelectorAll('#lKind button').forEach(x => x.classList.toggle('on', x === b)); render(); });
    el.querySelectorAll('#lLayout button').forEach(b => b.onclick = () => { layout = b.dataset.l; try { localStorage.setItem('me_lib_layout', layout); } catch (e) { } paintLayout(); render(); });
    el.querySelector('#lQ').oninput = e => { q = e.target.value.toLowerCase(); render(); };
    el.querySelector('#lSort').onchange = e => { sort = e.target.value; render(); };
    el.querySelector('#lRefresh').onclick = load;
    el.querySelector('#lFolder').onclick = (e) => folderShortcuts(e);
    el.querySelector('#lConv').onclick = () => go('convert', { paths: [...sel] });
    el.querySelector('#lComp').onclick = () => go('compress', { paths: [...sel] });
    el.querySelector('#lDel').onclick = () => del([...sel]);
    el.querySelector('#lClr').onclick = () => { sel.clear(); render(); };
    paintLayout();
    on('sse:finished', () => { if (state.view === 'library') load(); });
  },
  show() { load(); },
};
export default view;

function paintLayout() { root.querySelectorAll('#lLayout button').forEach(b => b.classList.toggle('on', b.dataset.l === layout)); }

async function load() {
  try {
    const r = await api('/api/files');
    files = r.files || []; folder = r.folder;
    root.querySelector('#lInfo').textContent = `${files.length} fichier(s) · ${r.total_size || '0 o'} `;
    render();
  } catch (e) { root.querySelector('#lBox').innerHTML = `<div class="dq-err">${esc(e.message)}</div>`; }
}

function filtered() {
  let f = files.filter(x => kind === 'all' || x.kind === kind);
  if (q) f = f.filter(x => x.name.toLowerCase().includes(q));
  if (sort === 'name') f.sort((a, b) => a.name.localeCompare(b.name, 'fr'));
  else if (sort === 'size') f.sort((a, b) => b.size - a.size);
  else f.sort((a, b) => b.mtime - a.mtime);
  return f;
}

function render() {
  const f = filtered();
  const box = root.querySelector('#lBox');
  root.querySelector('#lSelBar').classList.toggle('hidden', !sel.size);
  root.querySelector('#lSelN').textContent = `${sel.size} sélectionné(s)`;
  if (!f.length) {
    box.innerHTML = `<div class="empty glass card"><div class="ico">${icon('library', 30)}</div><h3>${files.length ? 'Aucun fichier ne correspond' : 'Bibliothèque vide'}</h3><div class="small">Les fichiers téléchargés apparaissent ici automatiquement.</div></div>`;
    return;
  }
  const shown = f.slice(0, 600);
  if (layout === 'grid') {
    box.innerHTML = `<div class="cards">${shown.map((x, i) => `<div class="mcard glass ${sel.has(x.path) ? 'selected' : ''}" data-i="${i}">
      <input type="checkbox" class="sel" ${sel.has(x.path) ? 'checked' : ''}>
      <div class="thumb">${x.kind === 'other' ? icon('sheet', 30) : `<img src="${esc(thumbUrl(x.path))}" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('span'),{innerHTML:'${x.kind === 'audio' ? 'Audio' : 'Aperçu indisponible'}',className:'tiny muted'}))">`}</div>
      <div class="ov"><div class="play-ov">${icon('play', 22)}</div></div>
      <div class="mc-b"><div class="mc-t" title="${esc(x.name)}">${esc(x.name)}</div><div class="mc-m"><span class="ext">${esc(x.ext)}</span><span>${esc(x.size_str)}</span><span>${ago(x.mtime)}</span></div></div></div>`).join('')}</div>`;
  } else {
    box.innerHTML = `<div class="card glass lib-list" style="padding:6px">${shown.map((x, i) => `<div class="lrow" data-i="${i}"><input type="checkbox" class="sel" ${sel.has(x.path) ? 'checked' : ''} style="accent-color:var(--accent)">
      <div class="thumb">${x.kind === 'other' ? icon('sheet', 18) : `<img src="${esc(thumbUrl(x.path))}" loading="lazy" onerror="this.remove()">`}</div>
      <span class="ext">${esc(x.ext)}</span><span class="grow ellipsis" title="${esc(x.rel)}">${esc(x.rel)}</span><span class="small muted">${esc(x.size_str)}</span><span class="small muted" style="width:110px;text-align:right">${ago(x.mtime)}</span>
      <button class="btn icon sm ghost" data-m>${icon('more', 15)}</button></div>`).join('')}</div>`;
  }
  if (f.length > 600) box.insertAdjacentHTML('beforeend', `<div class="help">${icon('info', 15)} Affichage limité aux 600 premiers fichiers — utilisez la recherche.</div>`);
  box.querySelectorAll('[data-i]').forEach(c => {
    const x = shown[+c.dataset.i];
    c.onclick = (e) => { if (e.target.closest('.sel') || e.target.closest('[data-m]')) return; play(x, shown); };
    c.oncontextmenu = (e) => { e.preventDefault(); menu(e, x); };
    const m = c.querySelector('[data-m]'); if (m) m.onclick = (e) => { e.stopPropagation(); menu(e, x); };
    c.querySelector('.sel').onchange = (e) => { e.target.checked ? sel.add(x.path) : sel.delete(x.path); c.classList.toggle('selected', e.target.checked); root.querySelector('#lSelBar').classList.toggle('hidden', !sel.size); root.querySelector('#lSelN').textContent = `${sel.size} sélectionné(s)`; };
  });
}

function menu(e, x) {
  contextMenu(e.clientX, e.clientY, [
    { icon: 'play', label: 'Lire dans MediaExtract', run: () => play(x) },
    { icon: 'external', label: 'Ouvrir avec l’application par défaut', run: () => openFile(x.path) },
    { icon: 'folder', label: 'Afficher dans le dossier', run: () => reveal(x.path) },
    '-',
    { icon: 'convert', label: 'Convertir…', run: () => go('convert', { paths: [x.path] }) },
    { icon: 'compress', label: 'Compresser…', run: () => go('compress', { paths: [x.path] }) },
    { icon: 'edit', label: 'Renommer…', run: () => rename(x) },
    { icon: 'info', label: 'Informations', run: () => info(x) },
    '-',
    { icon: 'trash', label: 'Mettre à la corbeille', danger: true, run: () => del([x.path]) },
  ]);
}

async function rename(x) {
  const base = x.name.replace(/\.[^.]+$/, '');
  const n = await promptBox('Renommer', { value: base });
  if (!n || n === base) return;
  try { await api('/api/library/rename', { path: x.path, name: n }); toast('Fichier renommé', 'success'); load(); } catch (e) { toast(e.message, 'error'); }
}

async function del(paths) {
  const c = await confirmBox('Mettre à la corbeille', `${paths.length} fichier(s) seront placés dans la Corbeille de Windows (récupérables).`, { ok: 'Mettre à la corbeille', danger: true });
  if (!c) return;
  const r = await api('/api/library/delete', { paths });
  paths.forEach(p => sel.delete(p));
  toast(`${r.deleted} fichier(s) à la corbeille`, 'success');
  load();
}

async function info(x) {
  const m = modal({ title: x.name, icon: 'info', body: '<span class="spin"></span>', footer: '<button class="btn primary" data-close>Fermer</button>' });
  try {
    const r = await api('/api/library/info?path=' + encodeURIComponent(x.path));
    const i = r.info;
    m.body.innerHTML = `<dl class="kv"><dt>Fichier</dt><dd>${esc(x.path)}</dd><dt>Taille</dt><dd>${esc(i.size_str)}</dd>${i.duration ? `<dt>Durée</dt><dd>${Math.floor(i.duration / 60)} min ${Math.round(i.duration % 60)} s</dd>` : ''}${i.width ? `<dt>Image</dt><dd>${i.width} × ${i.height}${i.fps ? ' · ' + i.fps + ' i/s' : ''}</dd>` : ''}${i.vcodec ? `<dt>Codec vidéo</dt><dd>${esc(i.vcodec)}</dd>` : ''}${i.acodec ? `<dt>Codec audio</dt><dd>${esc(i.acodec)}${i.abitrate ? ' · ' + Math.round(i.abitrate / 1000) + ' kb/s' : ''}</dd>` : ''}${i.bitrate ? `<dt>Débit</dt><dd>${Math.round(i.bitrate / 1000)} kb/s</dd>` : ''}<dt>Modifié</dt><dd>${new Date(x.mtime * 1000).toLocaleString('fr-FR')}</dd></dl>`;
  } catch (e) { m.body.innerHTML = `<div class="dq-err">${esc(e.message)}</div>`; }
}

function play(x, list) {
  list = (list || filtered()).filter(f => f.kind !== 'other');
  let idx = Math.max(0, list.findIndex(f => f.path === x.path));
  const m = modal({ title: x.name, icon: x.kind === 'audio' ? 'music' : x.kind === 'image' ? 'image' : 'film', size: 'xl', body: '<div class="player"></div>',
    footer: `<button class="btn ghost" data-a="prev">${icon('chevronLeft', 16)} Précédent</button><button class="btn ghost" data-a="next">Suivant ${icon('chevronRight', 16)}</button><span class="grow"></span>
      <button class="btn outline" data-a="reveal">${icon('folder', 15)} Dossier</button><button class="btn outline" data-a="conv">${icon('convert', 15)} Convertir</button><button class="btn outline" data-a="comp">${icon('compress', 15)} Compresser</button><button class="btn primary" data-close>Fermer</button>` });
  const show = () => {
    const f = list[idx];
    m.el.querySelector('h3').textContent = f.name;
    const p = m.body.querySelector('.player');
    p.innerHTML = f.kind === 'video' ? `<video src="${esc(mediaUrl(f.path))}" controls autoplay></video>`
      : f.kind === 'audio' ? `<div style="display:flex;gap:18px;align-items:center"><img src="${esc(thumbUrl(f.path))}" style="width:180px;height:180px;object-fit:cover;border-radius:var(--radius)" onerror="this.style.display='none'"><div class="grow"><h3 style="margin-bottom:12px">${esc(f.name)}</h3><audio src="${esc(mediaUrl(f.path))}" controls autoplay style="background:none"></audio></div></div>`
      : `<img src="${esc(mediaUrl(f.path))}">`;
  };
  m.footer.querySelector('[data-a=prev]').onclick = () => { idx = (idx - 1 + list.length) % list.length; show(); };
  m.footer.querySelector('[data-a=next]').onclick = () => { idx = (idx + 1) % list.length; show(); };
  m.footer.querySelector('[data-a=reveal]').onclick = () => reveal(list[idx].path);
  m.footer.querySelector('[data-a=conv]').onclick = () => { m.close(); go('convert', { paths: [list[idx].path] }); };
  m.footer.querySelector('[data-a=comp]').onclick = () => { m.close(); go('compress', { paths: [list[idx].path] }); };
  show();
}
