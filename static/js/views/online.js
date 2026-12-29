// Vue « Navigateur » : un vrai navigateur avec la barre MediaExtract injectée dans chaque page.
import { api, state, on, icon, esc, toast, go, confirmBox, fmtDur } from '../core.js';
import { downloadOne, downloadUrls } from '../actions.js';

const SITES = [
  ['YouTube', 'https://www.youtube.com', '#ff0033', 'YT', 'Vidéos, playlists, chaînes'], ['YouTube Music', 'https://music.youtube.com', '#ff0033', '♪', 'Albums et titres'],
  ['TikTok', 'https://www.tiktok.com', '#111111', 'Tk', 'Vidéos courtes'], ['Instagram', 'https://www.instagram.com', '#d62976', 'Ig', 'Reels et publications'],
  ['Facebook', 'https://www.facebook.com', '#1877f2', 'f', 'Vidéos et reels'], ['X / Twitter', 'https://x.com', '#000000', 'X', 'Vidéos des posts'],
  ['Vimeo', 'https://vimeo.com', '#1ab7ea', 'V', 'Vidéos HD'], ['Dailymotion', 'https://www.dailymotion.com', '#0d0d0d', 'D', 'Vidéos'],
  ['Twitch', 'https://www.twitch.tv', '#9146ff', 'Tw', 'Rediffusions et clips'], ['SoundCloud', 'https://soundcloud.com', '#ff5500', 'SC', 'Musique'],
  ['Reddit', 'https://www.reddit.com', '#ff4500', 'R', 'Vidéos des posts'], ['Bilibili', 'https://www.bilibili.com', '#00a1d6', 'B', 'Vidéos'],
  ['Arte', 'https://www.arte.tv/fr', '#fa481c', 'A', 'Documentaires'], ['France TV', 'https://www.france.tv', '#2b2f88', 'F', 'Replay'],
  ['Rumble', 'https://rumble.com', '#85c742', 'Ru', 'Vidéos'], ['Bandcamp', 'https://bandcamp.com', '#1da0c3', 'Bc', 'Musique indépendante'],
];
let root, captured = null;

const view = {
  id: 'online', title: 'Navigateur', icon: 'globe', sub: 'Naviguez normalement : des boutons MediaExtract apparaissent dans les pages',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="card glass hero">
        <div class="row" style="align-items:flex-start;gap:18px">
          <div class="grow">
            <h1 style="font-size:1.45rem">Le navigateur qui <em>télécharge</em></h1>
            <div class="small muted" style="margin-top:6px;max-width:720px">Ouvrez un site ci-dessous ou tapez une adresse. Dans chaque page apparaît le panneau <b>MediaExtract</b> (en bas à droite) :
              <b>Cette vidéo</b>, <b>MP3</b>, <b>Toute la playlist</b>, <b>Images de la page</b>. Sur YouTube, un bouton apparaît aussi sur <b>chaque miniature</b> au survol. Raccourci dans une page : <kbd>Alt</kbd>+<kbd>D</kbd>.</div>
          </div>
        </div>
        <div class="urlbox" style="align-items:center">${icon('globe', 20)}
          <textarea id="brUrl" rows="1" placeholder="Adresse d’un site ou d’une vidéo (ex. youtube.com)…" spellcheck="false" style="padding:10px 0"></textarea>
          <button class="btn primary" id="brGo">${icon('external', 16)} Ouvrir</button>
          <button class="btn outline" id="brActive" title="Analyser la page actuellement ouverte dans le navigateur">${icon('search', 16)} Page active</button>
        </div>
        <div class="help" style="margin-top:12px" id="brHelp">${icon('lock', 15)} <span>Vos connexions (YouTube, Facebook, Instagram…) restent mémorisées dans ce navigateur dédié : connectez-vous une fois, et MediaExtract pourra télécharger les vidéos réservées aux membres, privées ou soumises à l’âge.</span></div>
      </div>
      <div id="capBox"></div>
      <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Sites populaires</div><div class="card-sub">Cliquez pour ouvrir dans le navigateur intégré</div></div></div>
        <div class="sites" data-tour="sites">${SITES.map(([n, u, c, l, d]) => `<div class="site glass" data-url="${u}"><div class="logo" style="background:${c}">${l}</div><div class="grow" style="min-width:0"><b>${n}</b><small class="ellipsis">${d}</small></div></div>`).join('')}</div>
      </div>
      <div class="grid2">
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Onglets ouverts</div><div class="card-sub">Téléchargez directement depuis un onglet</div></div><button class="btn sm ghost" id="tabsRefresh">${icon('retry', 14)}</button></div><div id="tabs"></div></div>
        <div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">Sessions connectées</div><div class="card-sub">Sites pour lesquels le navigateur intégré garde une connexion</div></div><button class="btn sm danger" id="clearCookies">${icon('trash', 14)} Tout déconnecter</button></div><div id="sessions"></div></div>
      </div>`;
    el.querySelectorAll('.site').forEach(s => s.onclick = () => openUrl(s.dataset.url));
    const inp = el.querySelector('#brUrl');
    inp.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); openUrl(inp.value.trim()); } };
    el.querySelector('#brGo').onclick = () => openUrl(inp.value.trim());
    el.querySelector('#brActive').onclick = analyzeActive;
    el.querySelector('#tabsRefresh').onclick = refresh;
    el.querySelector('#clearCookies').onclick = async () => {
      const c = await confirmBox('Déconnecter tous les sites', 'Les cookies du navigateur intégré seront effacés : vous devrez vous reconnecter à vos comptes.', { ok: 'Déconnecter', danger: true });
      if (c) { await api('/api/browser/clear-cookies', {}); toast('Sessions effacées', 'success'); refresh(); }
    };
    on('captured', d => { captured = d; renderCaptured(); });
  },
  async show(p) {
    refresh();
    if (p.captured) { try { const d = await api('/api/injected'); if (!d.empty) { captured = d; renderCaptured(); } } catch (e) { } }
  },
};
export default view;

async function openUrl(u) {
  if (!u) { toast('Tapez une adresse', 'error'); return; }
  try {
    const r = await api('/api/browser/open', { url: u });
    toast(r.mode === 'integrated' ? 'Page ouverte — utilisez le panneau MediaExtract en bas à droite de la page' : 'Ouvert dans votre navigateur habituel', 'success', { icon: 'globe' });
    setTimeout(refresh, 1500);
  } catch (e) { toast(e.message, 'error'); }
}

async function analyzeActive() {
  const st = await api('/api/browser/status');
  if (!st.active) { toast('Aucune page ouverte dans le navigateur intégré', 'error'); return; }
  go('home', { text: st.active.url, analyze: true });
}

async function refresh() {
  let st;
  try { st = await api('/api/browser/status'); } catch (e) { return; }
  const tabs = root.querySelector('#tabs');
  if (!st.available) {
    tabs.innerHTML = `<div class="help">${icon('info', 15)} <span>Le navigateur intégré (Microsoft Edge) n’est pas actif : les pages s’ouvrent dans votre navigateur habituel. Collez ensuite le lien dans « Télécharger ».</span></div>`;
  } else if (!st.tabs.length) {
    tabs.innerHTML = `<div class="small muted">Aucun onglet ouvert. Cliquez sur un site ci-dessus.</div>`;
  } else {
    tabs.innerHTML = st.tabs.map(t => `<div class="file-chip"><span class="grow ellipsis" title="${esc(t.url)}">${esc(t.url.replace(/^https?:\/\/(www\.)?/, ''))}</span>
      <button class="btn sm primary" data-dl="${esc(t.url)}">${icon('download', 14)}</button><button class="btn sm accent2" data-mp3="${esc(t.url)}">${icon('music', 14)}</button><button class="btn sm ghost" data-an="${esc(t.url)}" title="Analyser">${icon('search', 14)}</button></div>`).join('');
    tabs.querySelectorAll('[data-dl]').forEach(b => b.onclick = () => downloadOne(b.dataset.dl));
    tabs.querySelectorAll('[data-mp3]').forEach(b => b.onclick = () => downloadOne(b.dataset.mp3, { kind: 'audio', container: 'mp3', quality: '320' }));
    tabs.querySelectorAll('[data-an]').forEach(b => b.onclick = () => go('home', { text: b.dataset.an, analyze: true }));
  }
  try {
    const s = await api('/api/browser/sessions');
    const box = root.querySelector('#sessions');
    const known = ['youtube.com', 'google.com', 'facebook.com', 'instagram.com', 'tiktok.com', 'x.com', 'twitter.com', 'vimeo.com', 'twitch.tv', 'soundcloud.com', 'reddit.com', 'dailymotion.com'];
    const sites = (s.sites || []).filter(d => known.some(k => d.endsWith(k)));
    const uniq = [...new Set(sites.map(d => known.find(k => d.endsWith(k))))];
    box.innerHTML = uniq.length ? `<div class="row">${uniq.map(d => `<span class="tag ok">${icon('lock', 12)} ${esc(d)}</span>`).join('')}</div><div class="tiny muted" style="margin-top:10px">Ces sessions sont utilisées automatiquement pour vos téléchargements.</div>`
      : `<div class="small muted">Aucune connexion enregistrée. Pour une vidéo privée ou réservée, ouvrez le site ci-dessus et connectez-vous normalement.</div>`;
  } catch (e) { }
}

function renderCaptured() {
  const box = root.querySelector('#capBox');
  if (!captured) { box.innerHTML = ''; return; }
  const v = captured.videos || [], im = captured.images || [];
  box.innerHTML = `<div class="card glass"><div class="card-hd"><div class="ji" style="width:42px;height:42px;border-radius:13px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,var(--accent),var(--accent-2));color:#fff">${icon('download', 20)}</div>
    <div class="grow"><div class="card-title">Médias capturés</div><div class="card-sub ellipsis">${esc(captured.page_title || captured.url || '')}</div></div>
    ${im.length ? `<button class="btn outline" data-allimg>${icon('image', 15)} ${im.length} image(s)</button>` : ''}<button class="btn icon ghost" data-x>${icon('x', 15)}</button></div>
    ${v.length ? v.map((x, i) => `<div class="file-chip"><div class="thumb">${x.thumbnail ? `<img src="${esc(x.thumbnail)}">` : icon('film', 16)}</div><div class="grow" style="min-width:0"><div class="small bold ellipsis">${esc(x.title || 'Vidéo')}</div><div class="tiny muted ellipsis">${esc(x.url)}</div></div>${x.duration ? `<span class="tiny muted">${fmtDur(x.duration)}</span>` : ''}
      ${x.is_blob ? '<span class="tag warn" title="Flux protégé : utilisez « Cette vidéo » dans le panneau de la page">flux protégé</span>' : `<button class="btn sm primary" data-v="${i}">${icon('download', 14)}</button>`}</div>`).join('') : '<div class="small muted">Aucune vidéo directe trouvée sur cette page.</div>'}
    ${im.length ? `<div class="cards" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));margin-top:12px">${im.slice(0, 60).map((x, i) => `<div class="mcard glass" data-img="${i}" title="Télécharger"><div class="thumb"><img src="${esc(x.url)}" loading="lazy" referrerpolicy="no-referrer"></div></div>`).join('')}</div>` : ''}</div>`;
  box.querySelector('[data-x]').onclick = () => { captured = null; renderCaptured(); api('/api/injected/clear', {}); };
  box.querySelectorAll('[data-v]').forEach(b => b.onclick = () => downloadOne(v[+b.dataset.v].url, { title: v[+b.dataset.v].title }));
  box.querySelectorAll('[data-img]').forEach(c => c.onclick = () => api('/api/download', { url: im[+c.dataset.img].url, kind: 'image', title: im[+c.dataset.img].alt || 'image' }).then(() => toast('Image ajoutée', 'success')));
  const all = box.querySelector('[data-allimg]');
  if (all) all.onclick = async () => { for (const x of im) await api('/api/download', { url: x.url, kind: 'image', title: x.alt || 'image' }); toast(`${im.length} image(s) ajoutée(s)`, 'success'); };
}
