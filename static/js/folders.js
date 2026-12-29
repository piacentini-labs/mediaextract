// Destinations : dossiers par type, clés USB, sélecteur intégré (identique sous Windows et Linux).
import { api, state, icon, esc, modal, promptBox, toast, contextMenu, openFolder, fmtSize } from './core.js';

export const places = () => api('/api/places');
export function shortDir(p) {
  const parts = String(p || '').split(/[\\/]/).filter(Boolean);
  return parts.length > 1 ? parts[parts.length - 1] + (/^[A-Z]:$/i.test(parts[0]) && parts[0].toUpperCase() !== 'C:' ? ` (${parts[0]})` : '') : (p || '');
}
const freeTxt = (f) => f == null ? '' : `${fmtSize(f)} libres`;

// ── Sélecteur de dossier ou de fichiers ────────────────────────────────
function picker({ title, start, kind, files }) {
  return new Promise(async res => {
    let cur = null, done = false; const sel = new Set();
    const pl = await places();
    const end = (v) => { if (done) return; done = true; m.close(); res(v); };
    const m = modal({ title, icon: 'folderOpen', size: 'wide', onClose: () => { if (!done) { done = true; res(null); } },
      body: `<div class="fp"><aside class="fp-side scroll"></aside><div class="fp-main"><div class="row fp-bar"><button class="btn icon sm outline" data-up title="Dossier parent">${icon('up', 15)}</button><input class="input sm grow" data-path spellcheck="false" aria-label="Emplacement"><button class="btn sm outline" data-new>${icon('plus', 14)} Nouveau dossier</button></div><div class="fp-list scroll"></div></div></div>`,
      footer: `<span class="small muted grow" data-info></span><button class="btn ghost" data-close>Annuler</button><button class="btn primary" data-ok>${icon('check', 15)} ${files ? 'Ajouter' : 'Choisir ce dossier'}</button>` });
    const $ = (q) => m.el.querySelector(q);
    const side = (t, l) => l.length ? `<div class="nav-sep">${t}</div>` + l.map(x => `<button class="fp-place" data-p="${esc(x.path)}" title="${esc(x.path)}">${icon(x.usb ? 'usb' : x.ic || 'folder', 16)}<span class="ellipsis grow">${esc(x.name)}</span>${x.free != null ? `<small>${fmtSize(x.free)}</small>` : ''}</button>`).join('') : '';
    $('.fp-side').innerHTML = side('Clés USB', pl.drives.filter(d => d.usb)) + side('Raccourcis', pl.quick) + side('Disques', pl.drives.filter(d => !d.usb).map(d => ({ ...d, ic: 'database', name: `${d.name} (${d.path.replace('\\', '')})` })))
      + side('Favoris', (pl.favorites || []).map(f => ({ ...f, ic: 'star' }))) + side('Récents', (pl.recent || []).map(p => ({ path: p, name: shortDir(p), ic: 'clock' })));
    m.el.querySelectorAll('.fp-place').forEach(b => b.onclick = () => load(b.dataset.p));
    const info = () => { $('[data-info]').textContent = files ? `${sel.size} fichier(s) choisi(s)` : freeTxt(cur.free); $('[data-ok]').disabled = files ? !sel.size : false; };
    async function load(p) {
      let r; try { r = await api('/api/fs/list', { path: p, kind: files ? kind : undefined }); } catch (e) { toast(e.message, 'error'); return; }
      cur = r; $('[data-path]').value = r.path; $('[data-up]').disabled = !r.parent;
      m.el.querySelectorAll('.fp-place').forEach(b => b.classList.toggle('on', b.dataset.p === r.path));
      const box = $('.fp-list');
      box.innerHTML = r.dirs.map(d => `<button class="fp-row" data-d="${esc(d.path)}">${icon('folder', 17)}<span class="ellipsis">${esc(d.name)}</span></button>`).join('')
        + (files ? r.files.map(f => `<label class="fp-row"><input type="checkbox" value="${esc(f.path)}" ${sel.has(f.path) ? 'checked' : ''}><span class="ellipsis grow">${esc(f.name)}</span><small class="muted">${fmtSize(f.size)}</small></label>`).join('') : '')
        || `<div class="empty small">Ce dossier est vide${files ? '' : ' — vous pouvez le choisir'}.</div>`;
      box.scrollTop = 0;
      box.querySelectorAll('[data-d]').forEach(b => b.onclick = () => load(b.dataset.d));
      box.querySelectorAll('input').forEach(c => c.onchange = () => { c.checked ? sel.add(c.value) : sel.delete(c.value); info(); });
      info();
    }
    $('[data-up]').onclick = () => cur.parent && load(cur.parent);
    $('[data-path]').onkeydown = (e) => { if (e.key === 'Enter') load(e.target.value.trim()); };
    $('[data-new]').onclick = async () => { const n = await promptBox('Nouveau dossier', { placeholder: 'ex. Musique voiture', label: 'Créé dans : ' + cur.path, ok: 'Créer' }); if (n) try { load((await api('/api/fs/mkdir', { parent: cur.path, name: n })).path); } catch (e) { toast(e.message, 'error'); } };
    $('[data-ok]').onclick = () => end(files ? [...sel] : cur.path);
    load(start || (pl.kinds[kind] || pl.kinds.video).path);
  });
}
export const pickFolder = (o = {}) => picker({ title: 'Choisir un dossier', ...o });
export const pickFiles = (o = {}) => picker({ title: 'Choisir des fichiers', ...o, files: true });

// ── Menu « où ranger » ─────────────────────────────────────────────────
export async function folderMenu(e, { kind = 'video', current = '', onPick }) {
  const r = e.currentTarget.getBoundingClientRect();
  const pl = await places();
  const items = [{ icon: 'wand', label: `Automatique : ${pl.kinds[kind].label}`, run: () => onPick('') }];
  pl.drives.filter(d => d.usb).forEach(d => items.push({ icon: 'usb', label: `Clé USB ${d.name} (${d.path}) · ${freeTxt(d.free)}`, run: () => onPick(d.path) }));
  items.push({ icon: 'folderOpen', label: 'Choisir un dossier…', run: async () => { const p = await pickFolder({ start: current, kind }); if (p) onPick(p); } });
  const more = [...(pl.favorites || []).map(f => ({ icon: 'star', label: f.name, run: () => onPick(f.path) })), ...(pl.recent || []).slice(0, 5).map(p => ({ icon: 'clock', label: p, run: () => onPick(p) }))];
  if (more.length) items.push('-', ...more);
  contextMenu(r.left, r.bottom + 6, items);
}

// Bouton « dossier » de la barre du haut : ouvrir directement Vidéos, Musique, Images ou une clé
export async function folderShortcuts(e) {
  const r = e.currentTarget.getBoundingClientRect();
  const pl = await places();
  const ic = { video: 'film', audio: 'music', image: 'image' };
  contextMenu(r.right - 260, r.bottom + 6, [
    ...['video', 'audio', 'image'].map(k => ({ icon: ic[k], label: `Ouvrir ${pl.kinds[k].label}`, run: () => openFolder(pl.kinds[k].path) })),
    ...pl.drives.filter(d => d.usb).map(d => ({ icon: 'usb', label: `Ouvrir ${d.name} (${d.path})`, run: () => openFolder(d.path) })),
    ...(pl.recent || []).slice(0, 4).map(p => ({ icon: 'clock', label: p, run: () => openFolder(p) }))]);
}

// ── Réglage des dossiers par type ──────────────────────────────────────
export async function typeFolders(box) {
  const pl = await places();
  const ic = { video: 'film', audio: 'music', image: 'image' }, txt = { video: 'Les vidéos', audio: 'La musique et le son seul', image: 'Les images et miniatures' };
  box.innerHTML = ['video', 'audio', 'image'].map(k => [k, pl.kinds[k]]).map(([k, v]) => `<div class="srow"><div class="sl"><b>${icon(ic[k], 15)} ${txt[k]}</b><small class="ellipsis" title="${esc(v.path)}">${esc(v.path)}${v.free == null ? ' — absent' : ''}</small></div>
    <div class="sc"><button class="btn sm outline" data-ch="${k}">Changer</button>${(state.settings.folders || {})[k] || pl.mode === 'single' ? `<button class="btn sm ghost" data-rs="${k}" title="Revenir au dossier du système">${icon('retry', 14)}</button>` : ''}<button class="btn icon sm ghost" data-op="${esc(v.path)}" title="Ouvrir">${icon('external', 15)}</button></div></div>`).join('');
  const set = async (kind, folder) => { try { await api('/api/set-folder', { kind, folder }); state.settings = await api('/api/settings'); typeFolders(box); } catch (e) { toast(e.message, 'error'); } };
  box.querySelectorAll('[data-ch]').forEach(b => b.onclick = async () => { const p = await pickFolder({ start: pl.kinds[b.dataset.ch].path }); if (p) set(b.dataset.ch, p); });
  box.querySelectorAll('[data-rs]').forEach(b => b.onclick = () => set(b.dataset.rs, ''));
  box.querySelectorAll('[data-op]').forEach(b => b.onclick = () => openFolder(b.dataset.op));
}
