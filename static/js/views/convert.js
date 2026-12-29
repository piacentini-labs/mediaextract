// Vue « Conversion » : vidéo ↔ audio ↔ GIF, par lots, avec progression réelle.
import { api, icon, esc, toast } from '../core.js';
import { fileSelector, jobList } from './jobs_common.js';

const GROUPS = [
  ['Vidéo', [['mp4', 'MP4', 'universel'], ['mkv', 'MKV', 'polyvalent'], ['mov', 'MOV', 'Apple'], ['webm', 'WebM', 'web'], ['avi', 'AVI', 'ancien'], ['wmv', 'WMV', 'Windows'], ['flv', 'FLV', 'Flash'], ['3gp', '3GP', 'mobile']]],
  ['Audio', [['mp3', 'MP3', 'universel'], ['m4a', 'M4A', 'Apple'], ['flac', 'FLAC', 'sans perte'], ['wav', 'WAV', 'studio'], ['opus', 'Opus', 'efficace'], ['ogg', 'OGG', 'libre'], ['aac', 'AAC', 'compact'], ['aiff', 'AIFF', 'Mac']]],
  ['Spécial', [['gif', 'GIF', 'animé']]],
];
let root, sel, fmt = 'mp4';

const view = {
  id: 'convert', title: 'Conversion', icon: 'convert', sub: 'Changez de format en un clic — vidéo, audio, GIF animé',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="tool-grid">
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">1 · Fichiers</div><div class="card-sub">Un ou plusieurs fichiers (conversion par lot)</div></div></div><div id="cFiles"></div></div>
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">2 · Format de sortie</div><div class="card-sub" id="cHint"></div></div></div>
          ${GROUPS.map(([g, list]) => `<div class="fmt-group"><h4>${g}</h4><div class="fmt-grid">${list.map(([v, l, d]) => `<div class="fmt ${v === fmt ? 'on' : ''}" data-f="${v}">${l}<small>${d}</small></div>`).join('')}</div></div>`).join('')}
          <div id="cOpts"></div>
          <div class="row" style="margin-top:14px"><button class="btn primary lg" id="cGo" disabled>${icon('convert', 17)} Convertir</button><span class="small muted" id="cOut"></span></div>
        </div>
      </div>
      <div id="cJobs"></div>`;
    sel = fileSelector(el.querySelector('#cFiles'), { kind: 'media', onChange: upd });
    el.querySelectorAll('.fmt').forEach(f => f.onclick = () => { fmt = f.dataset.f; el.querySelectorAll('.fmt').forEach(x => x.classList.toggle('on', x === f)); opts(); upd(); });
    el.querySelector('#cGo').onclick = go_;
    jobList(el.querySelector('#cJobs'), 'convert');
    opts(); upd();
  },
  show(p) { if (p.paths) sel.set(p.paths); },
};
export default view;

function isAudio() { return GROUPS[1][1].some(x => x[0] === fmt); }

function opts() {
  const box = root.querySelector('#cOpts');
  if (fmt === 'gif') {
    box.innerHTML = `<div class="section-panel"><div class="row">
      <label class="field">Largeur<select class="select sm" id="oW"><option>320</option><option selected>480</option><option>640</option><option>800</option></select></label>
      <label class="field">Images/s<select class="select sm" id="oFps"><option>8</option><option selected>12</option><option>15</option><option>24</option></select></label>
      <label class="field">Début<input class="input sm" id="oS" placeholder="0:05" style="width:90px"></label>
      <label class="field">Fin<input class="input sm" id="oE" placeholder="0:12" style="width:90px"></label></div>
      <div class="tiny muted" style="margin-top:8px">Astuce : un GIF court (5–10 s) reste léger. Palette optimisée automatiquement.</div></div>`;
  } else if (isAudio()) {
    box.innerHTML = `<div class="section-panel"><div class="row">
      ${['mp3', 'm4a', 'aac', 'opus'].includes(fmt) ? `<label class="field">Débit audio<select class="select sm" id="oAb"><option value="">Automatique (excellent)</option><option>320</option><option>256</option><option>192</option><option>128</option><option>96</option></select></label>` : '<span class="small muted">Qualité maximale (sans perte ou équivalent).</span>'}
      <label class="field pro">Début<input class="input sm" id="oS" placeholder="optionnel" style="width:100px"></label>
      <label class="field pro">Fin<input class="input sm" id="oE" placeholder="optionnel" style="width:100px"></label></div></div>`;
  } else {
    box.innerHTML = `<div class="section-panel"><div class="row">
      <label class="field">Résolution<select class="select sm" id="oRes"><option value="">Identique</option><option value="2160">4K</option><option value="1080">1080p</option><option value="720">720p</option><option value="480">480p</option></select></label>
      <label class="field pro">Qualité<select class="select sm" id="oCrf"><option value="18">Excellente</option><option value="20" selected>Très bonne</option><option value="23">Bonne</option><option value="28">Légère</option></select></label>
      <label class="field pro">Début<input class="input sm" id="oS" placeholder="optionnel" style="width:100px"></label>
      <label class="field pro">Fin<input class="input sm" id="oE" placeholder="optionnel" style="width:100px"></label></div></div>`;
  }
}

function upd() {
  const n = sel ? sel.files.length : 0;
  root.querySelector('#cGo').disabled = !n;
  root.querySelector('#cGo').innerHTML = `${icon('convert', 17)} Convertir${n > 1 ? ` ${n} fichiers` : ''} en ${fmt.toUpperCase()}`;
  root.querySelector('#cHint').textContent = fmt === 'gif' ? 'Transforme un extrait vidéo en image animée' : isAudio() ? 'Extrait la piste audio' : 'Ré-encode en H.264 (accéléré par la carte graphique si disponible)';
  root.querySelector('#cOut').textContent = 'Le fichier converti est créé à côté de l’original.';
}

async function go_() {
  const v = (id) => { const e = root.querySelector('#' + id); return e ? e.value.trim() : ''; };
  const o = {};
  if (v('oW')) o.width = v('oW'); if (v('oFps')) o.fps = v('oFps'); if (v('oAb')) o.audio_bitrate = v('oAb');
  if (v('oRes')) o.resolution = v('oRes'); if (v('oCrf')) o.crf = v('oCrf'); if (v('oS')) o.start = v('oS'); if (v('oE')) o.end = v('oE');
  try {
    const r = await api('/api/convert', { paths: sel.files, format: fmt, options: o });
    toast(`${r.jobs.length} conversion(s) lancée(s)`, 'success');
  } catch (e) { toast(e.message, 'error'); }
}
