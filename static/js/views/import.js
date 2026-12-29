// Vue « Import en masse » : liens depuis CSV / Excel / ODS / Word / TXT ou texte collé.
import { api, state, icon, esc, toast, extractUrls } from '../core.js';
import { downloadUrls } from '../actions.js';

let root, urls = [], sel = new Set();

const view = {
  id: 'import', title: 'Import en masse', icon: 'sheet', sub: 'Des dizaines de liens d’un coup depuis un fichier ou un texte',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="grid2">
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Depuis un fichier</div><div class="card-sub">CSV, Excel (.xlsx), LibreOffice (.ods), Word (.docx), texte (.txt)</div></div></div>
          <label class="empty" id="iDrop" style="border:2px dashed rgba(var(--line),.18);border-radius:var(--radius);cursor:pointer;padding:36px 16px">
            <div class="ico">${icon('upload', 28)}</div><h3>Glissez un fichier ici ou cliquez</h3><div class="small">Les liens sont trouvés automatiquement, quelle que soit la colonne.</div>
            <input type="file" id="iFile" accept=".csv,.tsv,.txt,.xlsx,.xlsm,.xls,.ods,.docx" hidden>
          </label></div>
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Depuis un texte</div><div class="card-sub">E-mail, message, page web copiée… tout lien est détecté</div></div></div>
          <textarea class="textarea" id="iText" rows="6" placeholder="Collez ici n’importe quel texte contenant des liens…"></textarea>
          <button class="btn outline" id="iParse" style="margin-top:10px">${icon('search', 15)} Extraire les liens</button></div>
      </div>
      <div class="card glass hidden" id="iRes">
        <div class="card-hd"><div class="grow"><div class="card-title" id="iTitle"></div><div class="card-sub" id="iSub"></div></div>
          <label class="row small" style="cursor:pointer"><input type="checkbox" id="iAll" checked style="accent-color:var(--accent)"> Tout</label></div>
        <div class="pl-list scroll" id="iList"></div>
        <div class="row" style="margin-top:14px">
          <select class="select" id="iPreset" style="width:auto"></select>
          <button class="btn primary lg" id="iGo">${icon('download', 17)} Télécharger</button>
          <span class="small muted">Les playlists détectées sont développées automatiquement.</span>
        </div>
      </div>`;
    const inp = el.querySelector('#iFile');
    inp.onchange = () => inp.files[0] && upload(inp.files[0]);
    const drop = el.querySelector('#iDrop');
    drop.ondragover = e => { e.preventDefault(); e.stopPropagation(); drop.style.borderColor = 'var(--accent)'; };
    drop.ondragleave = () => { drop.style.borderColor = ''; };
    drop.ondrop = e => { e.preventDefault(); e.stopPropagation(); drop.style.borderColor = ''; const f = e.dataTransfer.files[0]; if (f) upload(f); };
    el.querySelector('#iParse').onclick = () => { const u = extractUrls(el.querySelector('#iText').value); if (!u.length) { toast('Aucun lien trouvé dans ce texte', 'error'); return; } show(u.map((x, i) => ({ row: i + 1, col: 'Texte', url: x })), 'Texte collé'); };
    el.querySelector('#iAll').onchange = e => { sel = e.target.checked ? new Set(urls.map((_, i) => i)) : new Set(); paint(); };
    el.querySelector('#iGo').onclick = async () => {
      const list = [...sel].sort((a, b) => a - b).map(i => urls[i].url);
      const p = (state.settings.presets || []).find(x => x.id === el.querySelector('#iPreset').value) || {};
      await downloadUrls(list, { preset: p.id, kind: p.kind, container: p.container, quality: p.quality });
    };
  },
  show(p) {
    const s = state.settings;
    root.querySelector('#iPreset').innerHTML = (s.presets || []).map(x => `<option value="${esc(x.id)}" ${x.id === s.active_preset ? 'selected' : ''}>${esc(x.name)}</option>`).join('');
    if (p.file) upload(p.file);
  },
};
export default view;

async function upload(file) {
  const fd = new FormData(); fd.append('file', file);
  try {
    const r = await api('/api/import-urls', fd);
    if (r.error) throw new Error(r.error);
    show(r.urls || [], file.name);
  } catch (e) { toast(e.message, 'error'); }
}

function show(list, name) {
  urls = list; sel = new Set(list.map((_, i) => i));
  root.querySelector('#iRes').classList.remove('hidden');
  root.querySelector('#iTitle').textContent = `${list.length} lien(s) trouvé(s)`;
  root.querySelector('#iSub').textContent = name;
  root.querySelector('#iList').innerHTML = list.length ? list.map((u, i) => `<label class="pl-row"><input type="checkbox" data-i="${i}" checked><span class="tiny muted" style="width:38px">L${u.row}</span><span class="grow small ellipsis">${esc(u.url)}</span><span class="tag">${esc(u.col || '')}</span></label>`).join('')
    : `<div class="empty small">Aucun lien http(s) dans ce fichier.</div>`;
  root.querySelectorAll('#iList input').forEach(cb => cb.onchange = () => { cb.checked ? sel.add(+cb.dataset.i) : sel.delete(+cb.dataset.i); paint(); });
  paint();
  root.querySelector('#iRes').scrollIntoView({ behavior: 'smooth' });
}
function paint() {
  root.querySelectorAll('#iList input').forEach(cb => cb.checked = sel.has(+cb.dataset.i));
  root.querySelector('#iGo').disabled = !sel.size;
  root.querySelector('#iGo').innerHTML = `${icon('download', 17)} Télécharger ${sel.size} lien(s)`;
}
