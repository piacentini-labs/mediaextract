/* MediaExtract — barre de téléchargement injectée dans les pages du navigateur intégré.
 * Compatible Trusted Types / CSP (YouTube) : aucune utilisation de innerHTML,
 * styles via adoptedStyleSheets, communication via la liaison CDP window.__meBridge. */
(function () {
  'use strict';
  if (window.top !== window) return;               // pas dans les iframes
  if (window.__meToolbarLoaded) return;
  window.__meToolbarLoaded = true;
  if (location.href.indexOf('__ME_APP_URL__') === 0) return;

  var pending = {}, seq = 0;
  window.__meReply = function (id, res) { var cb = pending[id]; if (cb) { delete pending[id]; cb(res); } };
  function call(action, data) {
    return new Promise(function (resolve) {
      if (typeof window.__meBridge !== 'function') { resolve({ ok: false, error: 'MediaExtract non connecté' }); return; }
      var id = ++seq; pending[id] = resolve;
      var msg = Object.assign({ id: id, action: action, page: location.href, title: document.title }, data || {});
      try { window.__meBridge(JSON.stringify(msg)); } catch (e) { delete pending[id]; resolve({ ok: false, error: String(e) }); }
      setTimeout(function () { if (pending[id]) { delete pending[id]; resolve({ ok: false, error: 'délai dépassé' }); } }, 20000);
    });
  }

  var PREF_KEY = '__me_prefs';
  var prefs = { quality: 'best', format: 'mp4', open: false, x: null, y: null };
  try { Object.assign(prefs, JSON.parse(localStorage.getItem(PREF_KEY) || '{}')); } catch (e) {}
  function savePrefs() { try { localStorage.setItem(PREF_KEY, JSON.stringify(prefs)); } catch (e) {} }

  var CSS = `
:host{all:initial}
*{box-sizing:border-box;font-family:'Segoe UI Variable','Segoe UI',system-ui,sans-serif}
.wrap{position:fixed;right:22px;bottom:22px;z-index:2147483646;display:flex;flex-direction:column;align-items:flex-end;gap:10px;pointer-events:none}
.pill{pointer-events:auto;display:flex;align-items:center;gap:8px;padding:9px 14px 9px 10px;border-radius:999px;cursor:pointer;
 background:linear-gradient(135deg,rgba(124,58,237,.96),rgba(219,39,119,.94));color:#fff;font-size:13px;font-weight:700;
 box-shadow:0 10px 30px rgba(76,29,149,.45),0 0 0 1px rgba(255,255,255,.18) inset;user-select:none;transition:transform .2s}
.pill:hover{transform:translateY(-2px)}
.pill .dot{width:22px;height:22px;border-radius:50%;background:rgba(255,255,255,.2);display:flex;align-items:center;justify-content:center}
.pill .badge{background:#fff;color:#7c3aed;border-radius:999px;padding:1px 7px;font-size:11px;font-weight:800}
.panel{pointer-events:auto;width:330px;border-radius:18px;padding:14px;color:#f1f5f9;
 background:rgba(17,16,35,.92);backdrop-filter:blur(18px) saturate(1.4);-webkit-backdrop-filter:blur(18px);
 box-shadow:0 24px 60px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.09) inset;display:none;animation:in .18s ease}
.panel.open{display:block}
@keyframes in{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}}
.hd{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.logo{width:26px;height:26px;border-radius:8px;background:linear-gradient(135deg,#7c3aed,#db2777);display:flex;align-items:center;justify-content:center}
.ttl{font-size:13px;font-weight:800;letter-spacing:.2px}
.sub{font-size:11px;color:#a5b4fc}
.x{margin-left:auto;background:none;border:0;color:#94a3b8;cursor:pointer;font-size:16px;padding:4px}
.x:hover{color:#fff}
.page{font-size:12px;color:#cbd5e1;background:rgba(255,255,255,.05);border-radius:10px;padding:8px 10px;margin-bottom:10px;
 overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.row{display:flex;gap:6px;margin-bottom:8px}
select{flex:1;background:rgba(255,255,255,.07);color:#f1f5f9;border:1px solid rgba(255,255,255,.12);border-radius:9px;padding:7px 8px;font-size:12px;outline:none}
select option{background:#1e1b3a;color:#f1f5f9}
.btn{flex:1;display:flex;align-items:center;justify-content:center;gap:6px;border:0;border-radius:11px;padding:10px 10px;font-size:12.5px;font-weight:700;cursor:pointer;color:#fff;transition:filter .15s,transform .1s}
.btn:active{transform:scale(.98)}
.btn:hover{filter:brightness(1.12)}
.p{background:linear-gradient(135deg,#7c3aed,#9333ea)}
.a{background:linear-gradient(135deg,#db2777,#e11d48)}
.l{background:linear-gradient(135deg,#0891b2,#2563eb)}
.g{background:rgba(255,255,255,.08);color:#e2e8f0}
.btn[disabled]{opacity:.4;cursor:default;filter:none}
.st{margin-top:6px;font-size:11.5px;color:#94a3b8;display:flex;align-items:center;gap:8px}
.bar{flex:1;height:5px;border-radius:5px;background:rgba(255,255,255,.08);overflow:hidden}
.bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#a78bfa,#f472b6);transition:width .4s}
.toast{pointer-events:auto;max-width:330px;background:rgba(17,16,35,.95);color:#fff;border-radius:12px;padding:10px 14px;font-size:12.5px;
 box-shadow:0 12px 30px rgba(0,0,0,.45);border-left:4px solid #a78bfa;animation:in .2s ease}
.toast.ok{border-left-color:#34d399}.toast.err{border-left-color:#f87171}
.tbtn{position:absolute;top:6px;left:6px;z-index:2147483645;display:flex;align-items:center;gap:5px;padding:5px 9px;border-radius:999px;border:0;cursor:pointer;
 background:rgba(124,58,237,.95);color:#fff;font:700 11.5px 'Segoe UI',system-ui,sans-serif;box-shadow:0 6px 16px rgba(0,0,0,.4);opacity:0;transition:opacity .15s,transform .15s;transform:scale(.9)}
`;
  // Styles du bouton posé sur les miniatures (hors shadow DOM) : via CSSOM uniquement
  function styleThumbBtn(b) {
    var st = b.style;
    st.position = 'absolute'; st.top = '6px'; st.left = '6px'; st.zIndex = '50';
    st.display = 'flex'; st.alignItems = 'center'; st.gap = '5px'; st.padding = '5px 10px';
    st.borderRadius = '999px'; st.border = '0'; st.cursor = 'pointer';
    st.background = 'linear-gradient(135deg,rgba(124,58,237,.97),rgba(219,39,119,.95))'; st.color = '#fff';
    st.font = "700 12px 'Segoe UI',system-ui,sans-serif"; st.boxShadow = '0 6px 16px rgba(0,0,0,.45)';
    st.opacity = '0'; st.transition = 'opacity .15s, transform .15s'; st.transform = 'scale(.9)';
    st.pointerEvents = 'auto';
  }

  function svg(paths, size) {
    var ns = 'http://www.w3.org/2000/svg', s = document.createElementNS(ns, 'svg');
    s.setAttribute('width', size || 16); s.setAttribute('height', size || 16); s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('fill', 'none'); s.setAttribute('stroke', 'currentColor'); s.setAttribute('stroke-width', '2.2');
    s.setAttribute('stroke-linecap', 'round'); s.setAttribute('stroke-linejoin', 'round');
    paths.forEach(function (d) { var p = document.createElementNS(ns, 'path'); p.setAttribute('d', d); s.appendChild(p); });
    return s;
  }
  var IC = {
    dl: ['M12 3v12', 'M7 10l5 5 5-5', 'M5 21h14'],
    music: ['M9 18V5l12-2v13', 'M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0z', 'M21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z'],
    list: ['M8 6h13', 'M8 12h13', 'M8 18h13', 'M3 6h.01', 'M3 12h.01', 'M3 18h.01'],
    img: ['M3 5h18v14H3z', 'M3 15l5-5 5 5', 'M14 13l2-2 5 5'],
    app: ['M4 4h16v16H4z', 'M4 9h16']
  };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  var host, root, panel, pill, badge, pageEl, statusTxt, barFill, plBtn, toastBox, qualSel, fmtSel;

  function build() {
    if (host && document.documentElement.contains(host)) return;
    host = document.createElement('mediaextract-toolbar');
    root = host.attachShadow({ mode: 'closed' });
    try { var sh = new CSSStyleSheet(); sh.replaceSync(CSS); root.adoptedStyleSheets = [sh]; }
    catch (e) { var stl = document.createElement('style'); stl.textContent = CSS; root.appendChild(stl); }
    var wrap = el('div', 'wrap');
    toastBox = el('div'); toastBox.style.display = 'flex'; toastBox.style.flexDirection = 'column'; toastBox.style.gap = '8px'; toastBox.style.alignItems = 'flex-end';
    panel = el('div', 'panel');
    var hd = el('div', 'hd'); var lg = el('div', 'logo'); lg.appendChild(svg(IC.dl, 15)); hd.appendChild(lg);
    var tt = el('div'); tt.appendChild(el('div', 'ttl', 'MediaExtract')); tt.appendChild(el('div', 'sub', 'Télécharger depuis cette page'));
    hd.appendChild(tt);
    var x = el('button', 'x', '✕'); x.title = 'Réduire'; x.onclick = function () { toggle(false); }; hd.appendChild(x);
    panel.appendChild(hd);
    pageEl = el('div', 'page', document.title); panel.appendChild(pageEl);

    var r1 = el('div', 'row');
    qualSel = el('select');
    [['best', 'Qualité maximale'], ['2160', '4K (2160p)'], ['1440', '1440p'], ['1080', '1080p Full HD'], ['720', '720p HD'], ['480', '480p'], ['360', '360p']]
      .forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; qualSel.appendChild(op); });
    fmtSel = el('select');
    [['mp4', 'MP4 vidéo'], ['mkv', 'MKV vidéo'], ['webm', 'WebM vidéo'], ['mp3', 'MP3 audio'], ['m4a', 'M4A audio'], ['flac', 'FLAC audio'], ['wav', 'WAV audio']]
      .forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; fmtSel.appendChild(op); });
    qualSel.value = prefs.quality; fmtSel.value = prefs.format;
    qualSel.onchange = function () { prefs.quality = qualSel.value; savePrefs(); };
    fmtSel.onchange = function () { prefs.format = fmtSel.value; savePrefs(); };
    r1.appendChild(qualSel); r1.appendChild(fmtSel); panel.appendChild(r1);

    var r2 = el('div', 'row');
    var bV = el('button', 'btn p'); bV.appendChild(svg(IC.dl, 15)); bV.appendChild(document.createTextNode('Cette vidéo'));
    bV.onclick = function () { download('video'); };
    var bA = el('button', 'btn a'); bA.appendChild(svg(IC.music, 15)); bA.appendChild(document.createTextNode('MP3'));
    bA.onclick = function () { download('audio'); };
    r2.appendChild(bV); r2.appendChild(bA); panel.appendChild(r2);

    var r3 = el('div', 'row');
    plBtn = el('button', 'btn l'); plBtn.appendChild(svg(IC.list, 15)); plBtn.appendChild(document.createTextNode('Toute la playlist'));
    plBtn.onclick = function () { download('playlist'); };
    r3.appendChild(plBtn); panel.appendChild(r3);

    var r4 = el('div', 'row');
    var bI = el('button', 'btn g'); bI.appendChild(svg(IC.img, 14)); bI.appendChild(document.createTextNode('Images de la page'));
    bI.onclick = captureMedia;
    var bO = el('button', 'btn g'); bO.appendChild(svg(IC.app, 14)); bO.appendChild(document.createTextNode('Ouvrir l’app'));
    bO.onclick = function () { call('focus_app'); };
    r4.appendChild(bI); r4.appendChild(bO); panel.appendChild(r4);

    var st = el('div', 'st'); statusTxt = el('span', null, 'Prêt'); var bar = el('div', 'bar'); barFill = el('i'); bar.appendChild(barFill);
    st.appendChild(statusTxt); st.appendChild(bar); panel.appendChild(st);

    pill = el('div', 'pill'); var dot = el('div', 'dot'); dot.appendChild(svg(IC.dl, 14)); pill.appendChild(dot);
    pill.appendChild(el('span', null, 'MediaExtract')); badge = el('span', 'badge', ''); badge.style.display = 'none'; pill.appendChild(badge);
    pill.title = 'Télécharger avec MediaExtract (Alt+D : télécharger directement)';
    pill.onclick = function () { toggle(); };

    wrap.appendChild(toastBox); wrap.appendChild(panel); wrap.appendChild(pill);
    root.appendChild(wrap);
    (document.body || document.documentElement).appendChild(host);
    if (prefs.open) toggle(true);
    refreshPage();
  }

  function toggle(force) {
    var open = force != null ? force : !panel.classList.contains('open');
    panel.classList.toggle('open', open);
    pill.style.display = open ? 'none' : 'flex';
    prefs.open = open; savePrefs();
    if (open) { refreshPage(); poll(); }
  }

  function toast(msg, kind) {
    var t = el('div', 'toast ' + (kind || ''), msg); toastBox.appendChild(t);
    setTimeout(function () { t.remove(); }, 4200);
  }

  function hasPlaylist() {
    var u = new URL(location.href);
    var l = u.searchParams.get('list');
    if (l && !/^RD/i.test(l)) return true;
    return /youtube\.com\/(playlist|@[^/]+\/?(videos|shorts|streams|playlists)?\/?$|channel\/)/i.test(location.href);
  }

  function refreshPage() {
    if (!pageEl) return;
    var t = document.title.replace(/^\(\d+\)\s*/, '').replace(/ - YouTube$/, '');
    pageEl.textContent = t || location.hostname;
    plBtn.disabled = !hasPlaylist();
    plBtn.title = plBtn.disabled ? 'Ouvrez une playlist ou une chaîne pour l’activer' : 'Télécharger toutes les vidéos de la playlist / chaîne';
  }

  function download(mode, url, title) {
    var fmt = fmtSel.value, audio = mode === 'audio' || /^(mp3|m4a|flac|wav)$/.test(fmt);
    var payload = {
      url: url || location.href, mode: mode, title: title || document.title,
      quality: audio ? '320' : qualSel.value, format: mode === 'audio' ? (/^(mp3|m4a|flac|wav)$/.test(fmt) ? fmt : 'mp3') : fmt
    };
    return call('download', payload).then(function (r) {
      if (r && r.ok) { toast(r.message || 'Ajouté à la file MediaExtract ✓', 'ok'); poll(); }
      else toast('Erreur : ' + ((r && r.error) || 'inconnue'), 'err');
      return r;
    });
  }

  function captureMedia() {
    var v = [], im = [], sv = {}, si = {};
    document.querySelectorAll('video,audio').forEach(function (e) {
      var s = e.currentSrc || e.src || '';
      if (s && !sv[s] && !/^blob:/.test(s)) { sv[s] = 1; v.push({ url: s, title: document.title, poster: e.poster || '', duration: e.duration || 0 }); }
    });
    try {
      performance.getEntriesByType('resource').forEach(function (r) {
        if (!sv[r.name] && /\.(mp4|webm|m3u8|mpd|mov|mp3|m4a)(\?|$)/i.test(r.name)) { sv[r.name] = 1; v.push({ url: r.name, title: document.title, duration: 0 }); }
      });
    } catch (e) {}
    document.querySelectorAll('img').forEach(function (e) {
      var s = e.currentSrc || e.src || '';
      if (s && !si[s] && !/^data:/.test(s) && e.naturalWidth > 80) { si[s] = 1; im.push({ url: s, w: e.naturalWidth, h: e.naturalHeight, alt: e.alt || '' }); }
    });
    call('capture', { videos: v, images: im }).then(function (r) {
      if (r && r.ok) toast(v.length + ' vidéo(s) et ' + im.length + ' image(s) envoyées dans MediaExtract', 'ok');
      else toast('Capture impossible', 'err');
    });
  }

  var pollTimer = null;
  function poll() {
    call('status').then(function (r) {
      if (!r || !r.ok) return;
      var s = r.summary || {};
      var n = (s.active || 0) + (s.queued || 0);
      badge.style.display = n ? 'inline-block' : 'none'; badge.textContent = n;
      if (n) {
        statusTxt.textContent = (s.active || 0) + ' en cours' + (s.queued ? ' · ' + s.queued + ' en attente' : '') + (s.speed ? ' · ' + s.speed : '');
        barFill.style.width = (r.progress || 0) + '%';
      } else { statusTxt.textContent = s.done ? 'Prêt · ' + s.done + ' terminé(s)' : 'Prêt'; barFill.style.width = '0%'; }
      clearTimeout(pollTimer);
      if (n || panel.classList.contains('open')) pollTimer = setTimeout(poll, n ? 1500 : 5000);
    });
  }

  // ── Boutons sur les miniatures YouTube ───────────────────────────────
  var isYT = /(^|\.)youtube\.com$/.test(location.hostname);
  function decorateThumbs() {
    if (!isYT) return;
    var anchors = document.querySelectorAll('a#thumbnail[href*="/watch?v="], a#thumbnail[href*="/shorts/"], a.reel-item-endpoint[href*="/shorts/"], a.yt-lockup-view-model-wiz__content-image[href*="/watch?v="], a.yt-lockup-view-model__content-image[href*="/watch?v="]');
    anchors.forEach(function (a) {
      if (a.dataset.meDone) return;
      a.dataset.meDone = '1';
      var holder = a.parentElement || a;
      if (getComputedStyle(holder).position === 'static') holder.style.position = 'relative';
      var b = document.createElement('button');
      b.type = 'button';
      b.title = 'Télécharger avec MediaExtract';
      styleThumbBtn(b);
      b.appendChild(svg(IC.dl, 13));
      b.appendChild(document.createTextNode('MediaExtract'));
      b.addEventListener('click', function (ev) {
        ev.preventDefault(); ev.stopPropagation(); ev.stopImmediatePropagation();
        var href = new URL(a.getAttribute('href'), location.origin).href.replace(/&list=[^&]+|&index=\d+|&pp=[^&]+/g, '');
        var card = a.closest('ytd-rich-item-renderer,ytd-video-renderer,ytd-grid-video-renderer,ytd-compact-video-renderer,ytd-playlist-video-renderer,ytd-reel-item-renderer,yt-lockup-view-model');
        var t = card ? (card.querySelector('#video-title,h3,.yt-lockup-metadata-view-model-wiz__title,.yt-lockup-metadata-view-model__title') || {}).textContent : '';
        b.style.background = '#16a34a';
        download('video', href, (t || '').trim()).then(function () { setTimeout(function () { b.style.background = 'linear-gradient(135deg,rgba(124,58,237,.97),rgba(219,39,119,.95))'; }, 1800); });
      }, true);
      holder.addEventListener('mouseenter', function () { b.style.opacity = '1'; b.style.transform = 'scale(1)'; });
      holder.addEventListener('mouseleave', function () { b.style.opacity = '0'; b.style.transform = 'scale(.9)'; });
      holder.appendChild(b);
    });
  }

  // ── Bouton sur les lecteurs <video> des autres sites ─────────────────
  var floatBtn = null, floatTarget = null;
  function videoHover(ev) {
    if (isYT) return;
    var v = ev.target;
    if (!v || v.tagName !== 'VIDEO') return;
    var r = v.getBoundingClientRect();
    if (r.width < 220 || r.height < 120) return;
    floatTarget = v;
    if (!floatBtn) {
      floatBtn = document.createElement('button');
      styleThumbBtn(floatBtn);
      floatBtn.style.position = 'fixed';
      floatBtn.appendChild(svg(IC.dl, 13));
      floatBtn.appendChild(document.createTextNode('Télécharger cette vidéo'));
      floatBtn.addEventListener('click', function (e) {
        e.preventDefault(); e.stopPropagation();
        var src = floatTarget && (floatTarget.currentSrc || floatTarget.src) || '';
        download('video', /^https?:/.test(src) && !/\.m3u8|\.mpd/.test(src) ? src : location.href);
      }, true);
      (document.body || document.documentElement).appendChild(floatBtn);
    }
    floatBtn.style.top = Math.max(8, r.top + 10) + 'px';
    floatBtn.style.left = Math.max(8, r.left + 10) + 'px';
    floatBtn.style.opacity = '1'; floatBtn.style.transform = 'scale(1)';
    clearTimeout(floatBtn._t);
    floatBtn._t = setTimeout(function () { floatBtn.style.opacity = '0'; }, 3500);
  }

  function boot() {
    build();
    decorateThumbs();
    var t = null;
    new MutationObserver(function () {
      if (t) return;
      t = setTimeout(function () { t = null; if (!document.documentElement.contains(host)) build(); decorateThumbs(); }, 700);
    }).observe(document.documentElement, { childList: true, subtree: true });
    document.addEventListener('mouseover', videoHover, true);
    window.addEventListener('yt-navigate-finish', function () { setTimeout(refreshPage, 300); });
    var last = location.href;
    setInterval(function () { if (location.href !== last) { last = location.href; refreshPage(); } else if (pageEl && pageEl.textContent !== document.title) refreshPage(); }, 1200);
    document.addEventListener('keydown', function (e) {
      if (e.altKey && (e.key === 'd' || e.key === 'D')) { e.preventDefault(); download('video'); }
    }, true);
    poll();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
