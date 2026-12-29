// Actions de téléchargement partagées par toutes les vues.
import { api, state, toast, go } from './core.js';

export function currentPreset() {
  const s = state.settings;
  return (s.presets || []).find(p => p.id === s.active_preset) || (s.presets || [])[0] || { kind: 'video', container: 'mp4', quality: 'best' };
}

// Envoie des groupes de liens [{ name, urls, folder, options }] ; le choix commun est dans options.
export async function downloadGroups(groups, options) {
  try {
    const r = await api('/api/downloads/groups', { groups, options });
    toast(`${r.count} élément(s) dans la file`, 'success', { actions: [{ label: 'Voir la file', icon: 'queue', run: () => go('queue') }], duration: 5000 });
    return r;
  } catch (e) { toast(e.message, 'error', { duration: 9000 }); return null; }
}

export async function downloadUrls(urls, overrides = {}, { silent } = {}) {
  urls = (urls || []).filter(Boolean);
  if (!urls.length) { toast('Aucun lien valide', 'error'); return null; }
  const p = currentPreset();
  const options = Object.assign({ preset: p.id, kind: p.kind, container: p.container, quality: p.quality }, overrides);
  try {
    const r = await api('/api/downloads/batch', { urls, options, expand_playlists: overrides.expand_playlists !== false });
    if (!silent) toast(`${r.count} élément(s) ajouté(s) à la file`, 'success', { actions: [{ label: 'Voir la file', icon: 'queue', run: () => go('queue') }], duration: 5000 });
    return r;
  } catch (e) { toast(e.message, 'error'); return null; }
}

export async function downloadOne(url, overrides = {}) {
  const p = currentPreset();
  const body = Object.assign({ url, preset: p.id, kind: p.kind, container: p.container, quality: p.quality }, overrides);
  try {
    const r = await api('/api/download', body);
    toast(overrides.playlist ? 'Playlist envoyée : analyse puis téléchargement…' : 'Ajouté à la file', 'success',
      { actions: [{ label: 'Voir la file', icon: 'queue', run: () => go('queue') }], duration: 4500 });
    return r;
  } catch (e) { toast(e.message, 'error'); return null; }
}

export const dlAction = (id, action, body) => api(`/api/download/${id}/${action}`, body || {});
