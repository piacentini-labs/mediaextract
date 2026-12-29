// Vue « Abonnements » : nouvelles vidéos d'une chaîne / playlist téléchargées automatiquement.
import { api, state, on, icon, esc, toast, ago, confirmBox } from '../core.js';

let root;

const view = {
  id: 'subs', title: 'Abonnements', icon: 'rss', sub: 'Les nouvelles vidéos de vos chaînes, téléchargées toutes seules',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="card glass hero">
        <h1 style="font-size:1.45rem">Ne ratez plus <em>aucune</em> nouveauté</h1>
        <div class="small muted" style="margin-top:6px">Ajoutez une chaîne YouTube, une playlist ou un profil : MediaExtract vérifie régulièrement et télécharge automatiquement chaque nouvelle vidéo avec le préréglage choisi.</div>
        <div class="urlbox" style="align-items:center">${icon('rss', 20)}
          <textarea id="sUrl" rows="1" placeholder="Lien d’une chaîne (youtube.com/@nom), d’une playlist, d’un profil…" spellcheck="false" style="padding:10px 0"></textarea>
          <button class="btn primary" id="sAdd">${icon('plus', 16)} S’abonner</button>
        </div>
        <div class="opts">
          <label class="row small">Préréglage <select class="select sm" id="sPreset" style="width:auto"></select></label>
          <label class="row small">Vérifier toutes les <select class="select sm" id="sInt" style="width:auto"><option value="1">heures</option><option value="3">3 h</option><option value="6" selected>6 h</option><option value="12">12 h</option><option value="24">24 h</option></select></label>
          <label class="row small">Télécharger aussi les <select class="select sm" id="sBack" style="width:auto"><option value="0">0 dernières</option><option value="1">1 dernière</option><option value="3">3 dernières</option><option value="5">5 dernières</option><option value="10">10 dernières</option></select></label>
          <label class="row small" style="cursor:pointer"><input type="checkbox" id="sAuto" checked style="accent-color:var(--accent)"> Téléchargement automatique</label>
        </div>
      </div>
      <div class="row" style="margin-bottom:12px"><span class="small muted" id="sInfo"></span><span class="grow"></span><button class="btn sm outline" id="sCheckAll">${icon('retry', 14)} Tout vérifier maintenant</button></div>
      <div id="sList"></div>`;
    el.querySelector('#sAdd').onclick = add;
    el.querySelector('#sUrl').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); add(); } };
    el.querySelector('#sCheckAll').onclick = () => api('/api/subs/all/check', {}).then(() => toast('Vérification en cours…', 'info'));
    on('subs', render);
    on('settings', presets);
  },
  show(p) { presets(); if (p.url) root.querySelector('#sUrl').value = p.url; api('/api/subs').then(l => { state.subs = l; render(); }); },
};
export default view;

function presets() {
  const s = state.settings;
  root.querySelector('#sPreset').innerHTML = (s.presets || []).map(p => `<option value="${esc(p.id)}" ${p.id === s.active_preset ? 'selected' : ''}>${esc(p.name)}</option>`).join('');
}

async function add() {
  const url = root.querySelector('#sUrl').value.trim();
  if (!url) return;
  const btn = root.querySelector('#sAdd'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Lecture…';
  try {
    const r = await api('/api/subs', { url, preset: root.querySelector('#sPreset').value, interval_h: Number(root.querySelector('#sInt').value),
      auto: root.querySelector('#sAuto').checked, backlog: Number(root.querySelector('#sBack').value) });
    toast(`Abonné à « ${r.sub.title} »`, 'success');
    root.querySelector('#sUrl').value = '';
  } catch (e) { toast(e.message, 'error'); }
  btn.disabled = false; btn.innerHTML = `${icon('plus', 16)} S’abonner`;
}

function render() {
  const list = state.subs || [];
  root.querySelector('#sInfo').textContent = list.length ? `${list.length} abonnement(s) · ${state.settings.subs_enabled === false ? 'surveillance désactivée dans les Paramètres' : 'surveillance active tant que MediaExtract est ouvert'}` : '';
  const box = root.querySelector('#sList');
  if (!list.length) { box.innerHTML = `<div class="empty glass card"><div class="ico">${icon('rss', 28)}</div><h3>Aucun abonnement</h3><div class="small">Collez le lien d’une chaîne ci-dessus. Exemple : https://www.youtube.com/@NASA</div></div>`; return; }
  const presetName = id => ((state.settings.presets || []).find(p => p.id === id) || {}).name || id;
  box.innerHTML = list.map(s => `<div class="card glass tight" data-id="${s.id}">
    <div class="row" style="flex-wrap:nowrap">
      <div class="thumb" style="width:120px;height:68px">${s.thumbnail ? `<img src="${esc(s.thumbnail)}" referrerpolicy="no-referrer" onerror="this.remove()">` : icon('rss', 24)}</div>
      <div class="grow" style="min-width:0">
        <div class="row" style="flex-wrap:nowrap"><b class="ellipsis">${esc(s.title)}</b>${s.enabled === false ? '<span class="tag">en pause</span>' : '<span class="tag ok">actif</span>'}${s.new_total ? `<span class="tag accent">${s.new_total} nouveauté(s)</span>` : ''}</div>
        <div class="tiny muted ellipsis">${esc(s.url)}</div>
        <div class="dq-line" style="margin-top:4px"><span>${icon('clock', 12)} vérifié ${ago(s.last_check)}</span><span>toutes les ${s.interval_h} h</span><span>${icon('star', 12)} ${esc(presetName(s.preset))}</span><span>${s.auto ? 'téléchargement auto' : 'notification seulement'}</span></div>
        ${s.error ? `<div class="dq-err" style="margin-top:6px">${esc(s.error)}</div>` : ''}
      </div>
      <div class="dq-acts">
        <button class="btn icon sm ghost" data-a="check" title="Vérifier maintenant">${icon('retry', 16)}</button>
        <button class="btn icon sm ghost" data-a="toggle" title="${s.enabled === false ? 'Reprendre' : 'Mettre en pause'}">${icon(s.enabled === false ? 'play' : 'pause', 16)}</button>
        <button class="btn icon sm ghost" data-a="open" title="Ouvrir la chaîne">${icon('external', 16)}</button>
        <button class="btn icon sm ghost" data-a="del" title="Se désabonner">${icon('trash', 16)}</button>
      </div>
    </div>
    ${(s.latest || []).length ? `<div class="row" style="margin-top:10px;flex-wrap:nowrap;overflow:hidden">${s.latest.map(v => `<div class="thumb" style="width:132px;height:74px" title="${esc(v.title)}">${v.thumbnail ? `<img src="${esc(v.thumbnail)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</div>`).join('')}</div>` : ''}
  </div>`).join('');
  box.querySelectorAll('[data-id]').forEach(c => c.querySelectorAll('[data-a]').forEach(b => b.onclick = async () => {
    const id = c.dataset.id, s = list.find(x => x.id === id);
    if (b.dataset.a === 'check') { await api(`/api/subs/${id}/check`, {}); toast('Vérification lancée', 'info'); }
    if (b.dataset.a === 'toggle') { await api(`/api/subs/${id}`, { enabled: s.enabled === false }); }
    if (b.dataset.a === 'open') api('/api/browser/open', { url: s.url });
    if (b.dataset.a === 'del') { const ok = await confirmBox('Se désabonner', s.title, { ok: 'Se désabonner', danger: true }); if (ok) await api(`/api/subs/${id}/delete`, {}); }
  }));
}
