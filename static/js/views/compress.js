// Vue « Compresseur » : par taille cible (WhatsApp, Discord, e-mail…) ou par qualité, avec estimation.
import { api, icon, esc, toast, fmtSize } from '../core.js';
import { fileSelector, jobList } from './jobs_common.js';

const TARGETS = [['whatsapp', 'WhatsApp', 15.5, 'phone'], ['discord', 'Discord', 9.5, 'zap'], ['email', 'E-mail', 20, 'link'], ['teams', 'Teams / Slack', 45, 'user']];
const QUALS = [['max', 'Très petite', 0.22], ['small', 'Petite', 0.35], ['balanced', 'Équilibrée', 0.5], ['high', 'Haute', 0.72], ['visually_lossless', 'Quasi parfaite', 0.9]];
let root, sel, mode = 'target', target = 'whatsapp', custom = 50, qual = 2, res = '', codec = 'h264', probe = null, hw = [];

const view = {
  id: 'compress', title: 'Compresseur', icon: 'compress', sub: 'Réduisez la taille de vos vidéos sans perte visible',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="tool-grid">
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">1 · Vidéos</div><div class="card-sub">Une ou plusieurs vidéos</div></div></div><div id="kFiles"></div></div>
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">2 · Objectif</div><div class="card-sub" id="kHw"></div></div>
            <div class="seg" id="kMode"><button data-m="target" class="on">${icon('zap', 14)} Taille cible</button><button data-m="quality">${icon('sliders', 14)} Qualité</button></div></div>
          <div id="kTarget" data-tour="targets">
            <div class="fmt-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr))">${TARGETS.map(([id, n, mb, ic]) => `<div class="fmt ${id === target ? 'on' : ''}" data-t="${id}">${icon(ic, 18)}<div>${n}</div><small>≤ ${String(mb).replace('.', ',')} Mo</small></div>`).join('')}
              <div class="fmt ${target === 'custom' ? 'on' : ''}" data-t="custom">${icon('edit', 18)}<div>Personnalisée</div><small><input class="input sm" id="kCustom" type="number" min="1" value="${custom}" style="width:70px;padding:2px 6px;text-align:center"> Mo</small></div></div>
          </div>
          <div id="kQual" class="hidden">
            <input type="range" min="0" max="4" value="${qual}" id="kQ"><div class="row small muted" style="justify-content:space-between;margin-top:6px">${QUALS.map(q => `<span>${q[1]}</span>`).join('')}</div>
          </div>
          <div class="row" style="margin-top:14px">
            <label class="field">Résolution max.<select class="select sm" id="kRes"><option value="">Originale</option><option value="1080">1080p</option><option value="720">720p</option><option value="480">480p</option><option value="360">360p</option></select></label>
            <label class="field pro">Codec<select class="select sm" id="kCodec"><option value="h264">H.264 (compatible partout)</option><option value="h265">H.265 (≈ 40 % plus léger)</option></select></label>
            <label class="field pro">Images/s<select class="select sm" id="kFps"><option value="">Originales</option><option value="30">30</option><option value="24">24</option></select></label>
            <label class="row small pro" style="margin-top:18px;cursor:pointer"><input type="checkbox" id="kNoAudio" style="accent-color:var(--accent)"> Sans le son</label>
          </div>
          <div class="estimate" style="margin-top:16px" id="kEst"></div>
          <div class="row" style="margin-top:14px"><button class="btn primary lg" id="kGo" disabled>${icon('compress', 17)} Compresser</button><span class="small muted">Le fichier compressé est créé à côté de l’original.</span></div>
        </div>
      </div>
      <div id="kJobs"></div>`;
    sel = fileSelector(el.querySelector('#kFiles'), { kind: 'video', onChange: async (files) => { probe = null; upd(); if (files.length) { try { probe = (await api('/api/probe?path=' + encodeURIComponent(files[0]))).info; } catch (e) { } upd(); } } });
    el.querySelectorAll('#kMode button').forEach(b => b.onclick = () => { mode = b.dataset.m; el.querySelectorAll('#kMode button').forEach(x => x.classList.toggle('on', x === b)); el.querySelector('#kTarget').classList.toggle('hidden', mode !== 'target'); el.querySelector('#kQual').classList.toggle('hidden', mode !== 'quality'); upd(); });
    el.querySelectorAll('[data-t]').forEach(t => t.onclick = (e) => { if (e.target.id === 'kCustom') return; target = t.dataset.t; el.querySelectorAll('[data-t]').forEach(x => x.classList.toggle('on', x === t)); upd(); });
    el.querySelector('#kCustom').oninput = (e) => { custom = Number(e.target.value) || 1; target = 'custom'; el.querySelectorAll('[data-t]').forEach(x => x.classList.toggle('on', x.dataset.t === 'custom')); upd(); };
    el.querySelector('#kQ').oninput = (e) => { qual = Number(e.target.value); upd(); };
    el.querySelector('#kRes').onchange = (e) => { res = e.target.value; upd(); };
    el.querySelector('#kCodec').onchange = (e) => { codec = e.target.value; upd(); };
    el.querySelector('#kGo').onclick = go_;
    jobList(el.querySelector('#kJobs'), 'compress');
    api('/api/engines/hw').then(r => { hw = r.encoders || []; upd(); }).catch(() => { });
    upd();
  },
  show(p) { if (p.paths) sel.set(p.paths); },
};
export default view;

function targetMb() { if (target === 'custom') return custom; return (TARGETS.find(t => t[0] === target) || [])[2]; }

function upd() {
  const n = sel ? sel.files.length : 0;
  root.querySelector('#kGo').disabled = !n;
  root.querySelector('#kGo').innerHTML = `${icon('compress', 17)} Compresser${n > 1 ? ` ${n} vidéos` : ''}`;
  const names = { nvenc: 'NVIDIA NVENC', qsv: 'Intel Quick Sync', amf: 'AMD AMF' };
  root.querySelector('#kHw').innerHTML = hw.length ? `${icon('cpu', 13)} Accélération matérielle : ${names[hw[0]] || hw[0]}` : 'Encodage par le processeur (qualité maximale)';
  const est = root.querySelector('#kEst');
  if (!probe || !probe.duration) { est.innerHTML = `<div class="ji" style="color:var(--accent)">${icon('info', 22)}</div><div class="small muted">Ajoutez une vidéo pour voir l’estimation de la taille finale.</div>`; return; }
  const src = probe.size || 0, dur = probe.duration;
  let out, warn = '';
  if (mode === 'target') {
    out = targetMb() * 1048576 * 0.97;
    const kbps = (targetMb() * 8 * 1024 * 0.95) / dur;
    const pix = (Number(res) || probe.height || 1080);
    if (kbps < pix * 0.6) warn = `Débit très bas (${Math.round(kbps)} kb/s) : choisissez une résolution plus petite pour garder une image nette.`;
    if (src && out >= src) { out = src; warn = 'La vidéo est déjà plus petite que la cible : elle sera simplement ré-encodée.'; }
  } else {
    const ratio = QUALS[qual][2] * (codec === 'h265' ? 0.65 : 1);
    const scale = res && probe.height && Number(res) < probe.height ? Math.pow(Number(res) / probe.height, 1.6) : 1;
    out = src * ratio * scale;
  }
  const gain = src ? Math.max(0, Math.round((1 - out / src) * 100)) : 0;
  est.innerHTML = `<div><div class="tiny muted">Original</div><div class="big">${fmtSize(src)}</div></div><div style="color:var(--accent)">${icon('chevronRight', 26)}</div>
    <div><div class="tiny muted">Estimation</div><div class="big">≈ ${fmtSize(out)}</div></div><span class="tag ok" style="font-size:.85rem">−${gain} %</span>
    <div class="grow small muted" style="text-align:right">${probe.width ? probe.width + '×' + probe.height + ' · ' : ''}${Math.floor(dur / 60)} min ${Math.round(dur % 60)} s${warn ? `<div style="color:var(--warn);margin-top:4px">${esc(warn)}</div>` : ''}</div>`;
}

async function go_() {
  const o = { codec, resolution: res || undefined };
  if (mode === 'target') o.target_mb = targetMb(); else o.quality = QUALS[qual][0];
  const fps = root.querySelector('#kFps').value; if (fps) o.fps = fps;
  if (root.querySelector('#kNoAudio').checked) o.remove_audio = true;
  try {
    const r = await api('/api/compress', { paths: sel.files, options: o });
    toast(`${r.jobs.length} compression(s) lancée(s)`, 'success');
  } catch (e) { toast(e.message, 'error'); }
}
