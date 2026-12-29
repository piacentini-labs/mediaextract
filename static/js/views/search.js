// Vue « Rechercher » : chercher sur YouTube / SoundCloud et télécharger sans ouvrir de navigateur.
import { api, icon, esc, toast, go, fmtNum, modal } from '../core.js';
import { downloadOne, downloadUrls } from '../actions.js';

let root, results = [], sel = new Set();

const view = {
  id: 'search', title: 'Rechercher', icon: 'search', sub: 'Trouvez et téléchargez sans quitter MediaExtract',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="card glass hero">
        <h1 style="font-size:1.45rem">Que voulez-vous <em>écouter</em> ou <em>regarder</em> ?</h1>
        <div class="urlbox" style="align-items:center">${icon('search', 20)}
          <textarea id="sq" rows="1" placeholder="Titre, artiste, sujet…" spellcheck="false" style="padding:10px 0"></textarea>
          <select class="select" id="ssite" style="width:auto"><option value="youtube">YouTube</option><option value="soundcloud">SoundCloud</option></select>
          <select class="select pro" id="slimit" style="width:auto"><option>12</option><option selected>24</option><option>48</option></select>
          <button class="btn primary" id="sgo">${icon('search', 16)} Rechercher</button>
        </div>
      </div>
      <div class="row hidden" id="sbar" style="margin-bottom:12px">
        <span class="small muted" id="scount"></span><span class="grow"></span>
        <button class="btn sm outline" id="sall">Tout sélectionner</button>
        <button class="btn sm primary" id="sdl" disabled>${icon('download', 14)} Télécharger la sélection</button>
        <button class="btn sm accent2" id="smp3" disabled>${icon('music', 14)} Sélection en MP3</button>
      </div>
      <div id="sres"></div>`;
    const q = el.querySelector('#sq');
    q.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); run(); } };
    el.querySelector('#sgo').onclick = run;
    el.querySelector('#sall').onclick = () => { if (sel.size === results.length) sel.clear(); else results.forEach((_, i) => sel.add(i)); paintSel(); };
    el.querySelector('#sdl').onclick = () => downloadUrls([...sel].map(i => results[i].url));
    el.querySelector('#smp3').onclick = () => downloadUrls([...sel].map(i => results[i].url), { kind: 'audio', container: 'mp3', quality: '320' });
  },
  show(p) { if (p.q) { root.querySelector('#sq').value = p.q; run(); } else setTimeout(() => root.querySelector('#sq').focus(), 50); },
};
export default view;

async function run() {
  const q = root.querySelector('#sq').value.trim();
  if (!q) return;
  const box = root.querySelector('#sres');
  box.innerHTML = `<div class="cards">${Array.from({ length: 8 }, () => `<div class="mcard glass"><div class="thumb" style="aspect-ratio:16/9"><span class="spin"></span></div><div class="mc-b"><div class="mc-t muted">Recherche…</div></div></div>`).join('')}</div>`;
  try {
    const r = await api('/api/search', { q, site: root.querySelector('#ssite').value, limit: Number(root.querySelector('#slimit').value) });
    results = r.results || []; sel.clear();
    render();
  } catch (e) { box.innerHTML = `<div class="card glass"><div class="dq-err">${esc(e.message)}</div></div>`; }
}

function render() {
  const box = root.querySelector('#sres');
  root.querySelector('#sbar').classList.toggle('hidden', !results.length);
  root.querySelector('#scount').textContent = `${results.length} résultat(s)`;
  if (!results.length) { box.innerHTML = `<div class="empty glass card"><div class="ico">${icon('search', 28)}</div><h3>Aucun résultat</h3></div>`; return; }
  box.innerHTML = `<div class="cards">${results.map((v, i) => `<div class="mcard glass" data-i="${i}">
    <input type="checkbox" class="sel" data-i="${i}">
    <div class="thumb">${v.thumbnail ? `<img src="${esc(v.thumbnail)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : icon('film', 28)}${v.duration_str ? `<span class="dur">${esc(v.duration_str)}</span>` : ''}</div>
    <div class="ov"><button class="btn sm primary" data-a="dl" title="Télécharger (préréglage actif)">${icon('download', 15)}</button><button class="btn sm accent2" data-a="mp3" title="MP3">${icon('music', 15)}</button><button class="btn sm" data-a="an" title="Choisir la qualité">${icon('sliders', 15)}</button><button class="btn sm" data-a="pv" title="Aperçu">${icon('play', 15)}</button></div>
    <div class="mc-b"><div class="mc-t" title="${esc(v.title)}">${esc(v.title)}</div><div class="mc-m"><span>${esc(v.uploader || '')}</span>${v.view_count ? `<span>${fmtNum(v.view_count)} vues</span>` : ''}</div></div></div>`).join('')}</div>`;
  box.querySelectorAll('.mcard').forEach(c => {
    const v = results[+c.dataset.i];
    c.querySelectorAll('[data-a]').forEach(b => b.onclick = (e) => {
      e.stopPropagation();
      if (b.dataset.a === 'dl') downloadOne(v.url, { title: v.title, thumbnail: v.thumbnail, uploader: v.uploader, duration: v.duration });
      if (b.dataset.a === 'mp3') downloadOne(v.url, { title: v.title, thumbnail: v.thumbnail, uploader: v.uploader, duration: v.duration, kind: 'audio', container: 'mp3', quality: '320' });
      if (b.dataset.a === 'an') go('home', { text: v.url, analyze: true });
      if (b.dataset.a === 'pv') preview(v);
    });
    c.querySelector('.sel').onchange = (e) => { e.target.checked ? sel.add(+c.dataset.i) : sel.delete(+c.dataset.i); paintSel(); };
  });
}

function paintSel() {
  root.querySelectorAll('.mcard').forEach(c => { const on = sel.has(+c.dataset.i); c.classList.toggle('selected', on); c.querySelector('.sel').checked = on; });
  root.querySelector('#sdl').disabled = root.querySelector('#smp3').disabled = !sel.size;
  root.querySelector('#sdl').innerHTML = `${icon('download', 14)} Télécharger ${sel.size || ''}`;
}

function preview(v) {
  const id = v.id && /youtube/.test(v.url) ? v.id : null;
  modal({ title: v.title, icon: 'play', size: 'wide',
    body: id ? `<iframe class="video-frame" src="https://www.youtube-nocookie.com/embed/${esc(id)}?autoplay=1" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>`
      : `<div class="help">${icon('info', 15)} Aperçu indisponible pour ce site.</div>`,
    footer: `<button class="btn ghost" data-close>Fermer</button><button class="btn primary" id="pvdl">${icon('download', 15)} Télécharger</button>` })
    .el.querySelector('#pvdl').onclick = () => downloadOne(v.url, { title: v.title, thumbnail: v.thumbnail });
}
