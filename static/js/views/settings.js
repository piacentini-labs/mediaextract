// Vue « Paramètres » : 11 onglets, enregistrement instantané, aperçu en direct de l'apparence.
import { api, state, on, icon, esc, toast, saveSettings, withT, confirmBox, modal, openFolder } from '../core.js';
import { THEMES, BACKGROUNDS, ACCENTS, applyAppearance } from '../theme.js';
import { pickFiles, typeFolders } from '../folders.js';
import { startTour } from '../tour.js';

const TABS = [
  ['general', 'sliders', 'Général'], ['downloads', 'download', 'Téléchargements'], ['formats', 'star', 'Formats & préréglages'],
  ['post', 'wand', 'Post-traitement'], ['network', 'wifi', 'Réseau & comptes'], ['appearance', 'palette', 'Apparence'],
  ['notifications', 'bell', 'Notifications & presse-papiers'], ['engines', 'cpu', 'Moteurs'], ['data', 'database', 'Données & sauvegarde'],
  ['shortcuts', 'keyboard', 'Raccourcis clavier'], ['about', 'info', 'À propos'],
];
let root, tab = 'general';

const view = {
  id: 'settings', title: 'Paramètres', icon: 'sliders', sub: 'Tout est enregistré instantanément',
  mount(el) {
    root = el;
    el.innerHTML = `<div class="settings"><div class="set-nav glass">${TABS.map(([id, ic, n]) => `<div class="nav-item" data-t="${id}">${icon(ic, 17)}<span>${n}</span></div>`).join('')}</div><div id="setBody"></div></div>`;
    el.querySelectorAll('.set-nav .nav-item').forEach(n => n.onclick = () => { tab = n.dataset.t; render(); });
    on('settings', () => { if (state.view === 'settings' && !root.contains(document.activeElement) ) render(); });
  },
  show(p) { if (p.tab) tab = p.tab; render(); },
};
export default view;

// ── Briques de formulaire ──────────────────────────────────────────────
const get = (path) => path.split('.').reduce((o, k) => (o || {})[k], state.settings);
function patchOf(path, val) { const keys = path.split('.'); const out = {}; let o = out; keys.slice(0, -1).forEach(k => { o = o[k] = {}; }); o[keys[keys.length - 1]] = val; return out; }
const row = (title, desc, ctrl, cls = '') => `<div class="srow ${cls}"><div class="sl"><b>${title}</b>${desc ? `<small>${desc}</small>` : ''}</div><div class="sc">${ctrl}</div></div>`;
const toggle = (k) => `<label class="toggle"><input type="checkbox" data-k="${k}" data-type="bool" ${get(k) ? 'checked' : ''}><i></i></label>`;
const select = (k, opts, type = 'str') => `<select class="select" data-k="${k}" data-type="${type}">${opts.map(([v, l]) => `<option value="${v}" ${String(get(k)) === String(v) ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
const input = (k, ph = '', type = 'str', w = 260) => `<input class="input" data-k="${k}" data-type="${type}" value="${esc(get(k) ?? '')}" placeholder="${esc(ph)}" style="width:${w}px">`;
const slider = (k, min, max, unit = '', step = 1) => `<div class="slider-row" style="width:300px"><input type="range" min="${min}" max="${max}" step="${step}" value="${get(k)}" data-k="${k}" data-type="num" data-live="1"><output>${get(k)}${unit}</output></div>`;
const card = (title, sub, body) => `<div class="card glass"><div class="card-hd"><div class="grow"><div class="card-title">${title}</div>${sub ? `<div class="card-sub">${sub}</div>` : ''}</div></div>${body}</div>`;

function render() {
  root.querySelectorAll('.set-nav .nav-item').forEach(n => n.classList.toggle('active', n.dataset.t === tab));
  const b = root.querySelector('#setBody');
  b.innerHTML = (SECTIONS[tab] || SECTIONS.general)();
  bind(b);
  (AFTER[tab] || (() => { }))(b);
}

function bind(b) {
  b.querySelectorAll('[data-k]').forEach(el => {
    const k = el.dataset.k, type = el.dataset.type;
    const val = () => type === 'bool' ? el.checked : type === 'num' ? Number(el.value) : el.value;
    if (el.dataset.live) {
      el.oninput = () => {
        const out = el.parentElement.querySelector('output'); if (out) out.textContent = el.value + (out.textContent.replace(/[\d.,-]/g, ''));
        if (k.startsWith('appearance.')) { const a = Object.assign({}, state.settings.appearance, { [k.split('.')[1]]: Number(el.value) }); applyAppearance(a); }
      };
      el.onchange = () => saveSettings(patchOf(k, val()), true);
    } else {
      el.onchange = () => saveSettings(patchOf(k, val()), type !== 'bool' && el.tagName === 'INPUT');
    }
  });
}

// ── Sections ───────────────────────────────────────────────────────────
const SECTIONS = {
  general: () => card('Général', 'Les réglages essentiels', `
    <div class="flabel" style="margin:0 0 4px">Où ranger les fichiers</div><div id="typeFolders"></div>
    ${row('Clé USB ou autre dossier', 'Sur l’écran Télécharger, le bouton dossier choisit une destination pour la commande en cours, sans changer ces réglages.', '')}
    ${row('Mode d’affichage', 'Simple : l’essentiel. Pro : découpe, sous-titres, SponsorBlock, programmation, options avancées.', select('mode', [['simple', 'Simple'], ['pro', 'Pro']]))}
    ${row('Notes d’aide', 'Afficher les encadrés d’explication dans l’interface.', toggle('help_notes'))}
    ${row('Terminer en arrière-plan', 'Si vous fermez la fenêtre pendant un téléchargement, il se termine quand même (notification à la fin).', toggle('finish_after_close'))}
    ${!/Windows/.test(navigator.userAgent) ? '' : row('Raccourcis Windows', 'Recréer les raccourcis « MediaExtract » sur le Bureau et dans le menu Démarrer.', `<button class="btn outline" data-act="shortcuts">${icon('plus', 15)} Créer</button>`)}
    <div id="installRow" class="hidden">${row('Installer sur cet ordinateur', 'Copie cette version portable dans vos programmes, avec les raccourcis et la désinstallation habituelle de Windows. Le dossier portable reste intact.', `<button class="btn outline" data-act="install">${icon('download', 15)} Installer</button>`)}</div>
    ${row('Visite guidée', 'Redécouvrir les fonctions principales en 30 secondes.', `<button class="btn outline" data-act="tour">${icon('wand', 15)} Lancer</button>`)}`),
  downloads: () => card('Téléchargements', 'Vitesse, organisation, noms de fichiers', `
    ${row('Téléchargements simultanés', '1 = l’un après l’autre. Les conversions, elles, se font toujours une par une pour garder l’ordinateur fluide.', select('max_concurrent', [1, 2, 3, 4, 5, 6, 8, 10].map(n => [n, n]), 'num'))}
    ${row('Accélération (fragments parallèles)', 'Accélère fortement YouTube et les flux segmentés.', select('fragments', [[1, 'Normale'], [4, 'Rapide (×4)'], [8, 'Turbo (×8)'], [16, 'Maximale (×16)']], 'num'), 'pro')}
    ${row('Limite de débit', 'Pour ne pas saturer votre connexion (0 = illimité).', `<div class="row" style="flex-wrap:nowrap">${input('rate_limit_kb', '0', 'num', 110)}<span class="small muted">Ko/s</span></div>`)}
    ${row('Nouvelles tentatives', 'En cas de coupure réseau.', select('retries', [[3, 3], [10, 10], [20, 20], [50, 50]], 'num'), 'pro')}
    ${row('Rangement automatique', 'Créer des sous-dossiers automatiquement.', select('organize', [['none', 'Aucun (tout dans le dossier)'], ['platform', 'Par site (YouTube, TikTok…)'], ['channel', 'Par chaîne / auteur'], ['date', 'Par mois (2026-10)']]))}
    ${row('Sous-dossier par playlist', 'Les vidéos d’une playlist sont rangées ensemble et numérotées.', toggle('playlist_subfolder'))}
    ${row('Modèle de nom de fichier', 'Variables : %(title)s, %(uploader)s, %(upload_date)s, %(id)s, %(resolution)s…', `<div class="col" style="align-items:flex-end">${input('filename_template', '%(title)s', 'str', 320)}<div class="row">${[['Titre', '%(title)s'], ['Auteur', '%(uploader)s'], ['Date', '%(upload_date>%Y-%m-%d)s'], ['ID', '%(id)s'], ['Résolution', '%(height)sp']].map(([l, v]) => `<span class="chip" data-tpl="${esc(v)}" style="padding:4px 9px;font-size:.72rem">+ ${l}</span>`).join('')}</div></div>`, 'pro')}
    ${row('Ne jamais retélécharger', 'Mémorise chaque vidéo téléchargée (archive) et l’ignore si elle revient — idéal pour les abonnements.', toggle('use_archive'))}
    ${row('Ignorer les fichiers existants', 'Activé : un fichier du même nom n’est pas retéléchargé. Désactivé : un nouveau fichier « Titre (2) » est créé (rien n’est jamais écrasé).', toggle('skip_existing'), 'pro')}
    ${row('Garder les fichiers partiels à l’annulation', 'Permet de reprendre plus tard un téléchargement annulé.', toggle('keep_partial_on_cancel'), 'pro')}
    ${row('Abonnements', 'Vérifier automatiquement les chaînes suivies.', toggle('subs_enabled'))}`),
  formats: () => card('Formats & qualité', 'Compatibilité et préréglages en un clic', `
    ${row('Compatibilité maximale (H.264)', 'Privilégie les flux lisibles partout (TV, téléphones, montage) pour les MP4 — sans ré-encodage.', toggle('compat_h264'))}
    ${row('Qualité audio par défaut', 'Pour les conversions MP3/M4A.', select('audio_quality', [['320', '320 kb/s (excellente)'], ['256', '256 kb/s'], ['192', '192 kb/s'], ['128', '128 kb/s (légère)']]))}
    <div class="divider"></div>
    <div class="row" style="margin-bottom:10px"><b class="grow">Préréglages</b><button class="btn sm outline" data-act="preset-add">${icon('plus', 14)} Nouveau</button><button class="btn sm ghost" data-act="preset-reset">${icon('retry', 14)} Valeurs d’origine</button></div>
    <div id="presetList"></div>`),
  post: () => card('Post-traitement', 'Ce que MediaExtract fait après le téléchargement', `
    ${row('Métadonnées', 'Titre, auteur, date, description intégrés au fichier.', toggle('embed_metadata'))}
    ${row('Pochette / miniature intégrée', 'La vignette devient la pochette (MP3, M4A, MP4, MKV…).', toggle('embed_thumbnail'))}
    ${row('Chapitres', 'Conserver les chapitres de la vidéo (navigation dans le lecteur).', toggle('embed_chapters'))}
    ${row('Sous-titres par défaut', 'Télécharger les sous-titres avec chaque vidéo.', toggle('subtitles'))}
    ${row('Langues des sous-titres', 'Codes séparés par des virgules (fr, en, es…).', input('subtitle_langs', 'fr,en', 'str', 160))}
    ${row('Sous-titres automatiques', 'Utiliser les sous-titres générés automatiquement si besoin.', toggle('auto_subtitles'), 'pro')}
    ${row('Incruster les sous-titres', 'Dans le fichier vidéo (sinon : fichier .srt séparé).', toggle('embed_subtitles'), 'pro')}
    ${row('SponsorBlock par défaut', 'Retirer automatiquement les passages sponsorisés des vidéos YouTube.', toggle('sponsorblock'))}
    ${row('Segments à retirer', '', `<div class="row" id="sbCats">${[['sponsor', 'Sponsors'], ['selfpromo', 'Autopromotion'], ['interaction', 'Rappels d’abonnement'], ['intro', 'Intros'], ['outro', 'Génériques'], ['preview', 'Aperçus'], ['music_offtopic', 'Hors-sujet musical']].map(([v, l]) => `<span class="chip ${(state.settings.sponsorblock_categories || []).includes(v) ? 'on' : ''}" data-sb="${v}">${l}</span>`).join('')}</div>`, 'pro')}
    ${row('Un fichier par chapitre', 'Par défaut pour tous les téléchargements (albums, compilations).', toggle('split_chapters'), 'pro')}`),
  network: () => card('Réseau & comptes', 'Connexions, proxy, Tor', `
    ${row('Source des cookies', 'Pour les vidéos réservées : la session du navigateur intégré est la plus fiable.', select('cookies_source', [['builtin', 'Navigateur intégré (recommandé)'], ['none', 'Aucun'], ['firefox', 'Firefox'], ['chrome', 'Chrome'], ['edge', 'Edge'], ['brave', 'Brave'], ['file', 'Fichier cookies.txt']]))}
    ${state.settings.cookies_source === 'file' ? row('Fichier cookies.txt', esc(state.settings.cookies_file || 'Aucun fichier choisi'), `<button class="btn outline" data-act="cookiefile">${icon('folderOpen', 15)} Choisir</button>`) : ''}
    ${row('Proxy', 'ex. http://127.0.0.1:8080 ou socks5://… (vide = connexion directe)', input('proxy', '', 'str', 280), 'pro')}
    ${row('Passer par Tor', 'Anonymat et sites .onion (Tor Browser doit être ouvert).', toggle('use_tor'))}
    ${row('Port SOCKS de Tor', 'Tor Browser : 9150 · service Tor : 9050', `<div class="row" style="flex-wrap:nowrap">${input('tor_port', '9150', 'num', 100)}<button class="btn outline" data-act="tortest">${icon('wifi', 15)} Tester</button></div>`)}
    ${row('Identité du navigateur (User-Agent)', 'Laisser vide sauf besoin particulier.', input('user_agent', 'automatique', 'str', 300), 'pro')}`),
  appearance: () => {
    const a = state.settings.appearance;
    return card('Thème', 'Couleurs de l’interface', `<div class="theme-grid">${THEMES.map(t => `<div class="theme-card ${a.theme === t.id ? 'on' : ''}" data-theme-id="${t.id}"><div class="tc-prev" style="background:linear-gradient(135deg,${t.c[0]},${t.c[0]} 40%,${t.c[1]}66,${t.c[2]}77)"><i style="background:${t.c[1]}"></i><i style="background:${t.c[2]}"></i></div><div class="tc-n">${t.name}</div></div>`).join('')}</div>
      <div class="srow"><div class="sl"><b>Couleur d’accent</b><small>Remplace la couleur principale du thème.</small></div><div class="sc">${ACCENTS.map(c => `<span class="color-dot ${(a.accent || '') === c ? 'on' : ''}" data-accent="${c}" style="background:${c || 'conic-gradient(var(--accent),var(--accent-2),var(--accent))'}" title="${c || 'Couleur du thème'}"></span>`).join('')}<input type="color" id="accentPick" value="${a.accent || '#8b5cf6'}" style="width:34px;height:34px;border:0;background:none;cursor:pointer" title="Couleur personnalisée"></div></div>`)
      + card('Fond d’écran', 'Fonds animés, votre image, ou l’image du jour', `<div class="bg-grid-sel" id="bgGrid">${BACKGROUNDS.map(bg => `<div class="bg-thumb bg-${bg.id} ${a.background === bg.id ? 'on' : ''}" data-bg="${bg.id}" style="position:relative;inset:auto;filter:none;animation:none"><span>${bg.name}</span></div>`).join('')}</div>
        <div class="row" style="margin-top:12px"><label class="btn outline">${icon('upload', 15)} Mon image…<input type="file" id="bgUp" accept="image/*" hidden></label><button class="btn outline" data-act="bing">${icon('sun', 15)} Image du jour (Bing)</button><span class="small muted" id="bgMsg"></span></div>
        <div class="bg-grid-sel" id="bgCustom" style="margin-top:12px"></div>`)
      + card('Effet verre & lisibilité', 'Réglages appliqués en direct', `
        ${row('Opacité des panneaux', 'Plus bas = plus transparent (le fond se voit à travers).', slider('appearance.panel_opacity', 20, 100, ' %'))}
        ${row('Flou du verre', 'Effet « verre dépoli » derrière les panneaux.', slider('appearance.glass_blur', 0, 40, ' px'))}
        ${row('Assombrir le fond', 'Améliore la lisibilité sur une image chargée.', slider('appearance.bg_dim', 0, 90, ' %'))}
        ${row('Flou du fond d’écran', '', slider('appearance.bg_blur', 0, 30, ' px'))}
        ${row('Arrondis', '', slider('appearance.radius', 4, 24, ' px'))}
        ${row('Taille du texte', '', slider('appearance.font_scale', 85, 125, ' %'))}
        ${row('Densité', '', select('appearance.density', [['comfortable', 'Confortable'], ['compact', 'Compacte']]))}
        ${row('Animations', 'Désactiver pour un PC plus ancien.', toggle('appearance.animations'))}
        ${row('Menu latéral réduit', 'Seulement les icônes.', toggle('appearance.sidebar_compact'))}
        <div class="row" style="margin-top:12px"><button class="btn ghost" data-act="reset-look">${icon('retry', 15)} Apparence d’origine</button></div>`);
  },
  notifications: () => card('Notifications & presse-papiers', '', `
    ${row('Son de fin', 'Petit carillon à la fin de chaque téléchargement.', toggle('notify_sound'))}
    ${row('Notifications Windows', 'Quand la fenêtre est en arrière-plan.', toggle('notify_windows'))}
    ${row('Presse-papiers intelligent', 'Que faire quand vous copiez un lien vidéo n’importe où dans Windows ?', select('clipboard_mode', [['notify', 'Me proposer de le télécharger'], ['auto', 'Le télécharger automatiquement'], ['off', 'Ne rien faire']]))}
    ${row('Tester', '', `<button class="btn outline" data-act="testnotif">${icon('bell', 15)} Notification d’essai</button>`)}`),
  engines: () => card('Moteurs', 'Composants qui font le travail', `<div id="engBox"><span class="spin"></span></div>
    ${row('Accélération matérielle (GPU)', 'Pour la conversion et la compression vidéo.', select('hw_accel', [['auto', 'Automatique'], ['none', 'Processeur uniquement'], ['nvenc', 'NVIDIA NVENC'], ['qsv', 'Intel Quick Sync'], ['amf', 'AMD AMF']]))}
    ${row('Fichiers convertis / compressés', 'Où créer les nouveaux fichiers.', select('jobs_output', [['same', 'À côté du fichier d’origine'], ['downloads', 'Dans le dossier de téléchargement']]))}`),
  data: () => card('Données & sauvegarde', 'Vos réglages, abonnements et tutoriels', `
    ${row('Exporter', 'Sauvegarde de tous vos réglages, préréglages, abonnements et tutoriels.', `<a class="btn outline" href="${withT('/api/settings/export')}" download>${icon('download', 15)} Exporter</a>`)}
    ${row('Importer', 'Restaurer une sauvegarde .json.', `<label class="btn outline">${icon('upload', 15)} Importer<input type="file" id="impSet" accept=".json" hidden></label>`)}
    ${row('Dossier des données', esc(state.home || ''), `<button class="btn outline" data-act="opendata">${icon('folderOpen', 15)} Ouvrir</button>`)}
    ${row('Journal', 'Pour comprendre un problème.', `<button class="btn outline" data-act="logs">${icon('info', 15)} Afficher</button><button class="btn ghost" data-act="openlogs">${icon('external', 15)}</button>`)}
    ${row('Réinitialiser', 'Remet tous les réglages à zéro (vos fichiers ne sont jamais touchés).', `<button class="btn danger" data-act="reset">${icon('retry', 15)} Réinitialiser</button>`)}
    ${row('Redémarrer MediaExtract', '', `<button class="btn outline" data-act="restart">${icon('retry', 15)} Redémarrer</button>`)}
    ${row('Quitter MediaExtract', 'Arrête le moteur et ferme toutes les fenêtres.', `<button class="btn danger" data-act="quit">${icon('power', 15)} Quitter</button>`)}`),
  shortcuts: () => card('Raccourcis clavier', 'Allez plus vite', [
    ['Ctrl + K', 'Palette de commandes (tout faire au clavier)'], ['Ctrl + V (n’importe où)', 'Coller des liens et lancer l’analyse'], ['Entrée', 'Analyser les liens de la zone de saisie'],
    ['Ctrl + 1 … 9', 'Aller directement à une section'], ['Ctrl + ,', 'Paramètres'], ['F1', 'Tutoriels'], ['Échap', 'Fermer une fenêtre'],
    ['Alt + D (dans une page du navigateur intégré)', 'Télécharger la vidéo de la page'], ['Double-clic (file d’attente)', 'Ouvrir le fichier terminé'], ['Clic droit', 'Menu d’actions partout'],
  ].map(([k, d]) => `<div class="shortcut-row"><span>${esc(d)}</span><span>${k.split(' + ').map(x => `<kbd>${esc(x)}</kbd>`).join(' + ')}</span></div>`).join('')),
  about: () => card('À propos', '', `<div class="row" style="align-items:center;gap:18px;margin-bottom:16px"><img src="/static/img/icon.png" style="width:72px;height:72px;border-radius:20px"><div><div class="brand-name" style="font-size:1.5rem">Media<span>Extract</span></div><div class="muted">Version ${esc(window.ME.version)} · téléchargeur & convertisseur multimédia</div></div></div>
    <p style="margin-bottom:12px">Créateur et développeur : <b>Jessy Piacentini</b> · Éditeur : <b>Piacentini Labs</b><br><span class="muted">Copyright © 2026 Jessy Piacentini. Logiciel libre sous licence GPL-3.0-only, sans aucune garantie.</span></p>
    <div class="help" style="margin-bottom:12px">${icon('info', 16)}<span><b>L’histoire du projet.</b> « Je pense à ce logiciel depuis plusieurs années. Pendant deux ans, je l’ai construit et amélioré pour mon usage personnel. J’ai ensuite décidé de le recréer à zéro, avec de nouvelles fonctions et les technologies d’aujourd’hui, et de le mettre en ligne. » — Jessy Piacentini</span></div>
    <div class="help" style="margin-bottom:12px">${icon('shield', 16)}<span><b>Compatible Smart App Control.</b> Sous Windows, MediaExtract est lancé par Python (signé Python Software Foundation) et s’affiche dans Microsoft Edge (signé Microsoft). Aucune fenêtre d’invite de commande ne s’ouvre jamais.</span></div>
    <dl class="kv"><dt>Code source</dt><dd>github.com/piacentini-labs/mediaextract</dd><dt>Site</dt><dd>jessy-piacentini.com/mediaextract</dd><dt>Moteur de téléchargement</dt><dd>yt-dlp (licence Unlicense)</dd><dt>Traitement audio/vidéo</dt><dd>FFmpeg</dd><dt>Interface</dt><dd>Microsoft Edge (mode application) + protocole DevTools</dd><dt>Serveur local</dt><dd>Flask, accessible uniquement depuis ce PC, protégé par jeton</dd></dl>`),
};

// ── Interactions spécifiques ───────────────────────────────────────────
const AFTER = {
  general: wireActs, downloads: (b) => { wireActs(b); b.querySelectorAll('[data-tpl]').forEach(c => c.onclick = () => { const i = b.querySelector('[data-k="filename_template"]'); i.value = (i.value + ' - ' + c.dataset.tpl).replace(/^ - /, ''); i.dispatchEvent(new Event('change')); }); },
  formats: (b) => { wireActs(b); presetList(b); }, network: wireActs, notifications: wireActs, data: (b) => { wireActs(b); const f = b.querySelector('#impSet'); f.onchange = async () => { const fd = new FormData(); fd.append('file', f.files[0]); try { await api('/api/settings/import', fd); toast('Sauvegarde restaurée', 'success'); location.reload(); } catch (e) { toast(e.message, 'error'); } }; },
  post: (b) => { b.querySelectorAll('[data-sb]').forEach(c => c.onclick = () => { c.classList.toggle('on'); saveSettings({ sponsorblock_categories: [...b.querySelectorAll('[data-sb].on')].map(x => x.dataset.sb) }, true); }); },
  appearance: (b) => {
    wireActs(b);
    b.querySelectorAll('[data-theme-id]').forEach(c => c.onclick = () => saveSettings({ appearance: { theme: c.dataset.themeId } }, true).then(render));
    b.querySelectorAll('[data-accent]').forEach(c => c.onclick = () => saveSettings({ appearance: { accent: c.dataset.accent } }, true).then(render));
    b.querySelector('#accentPick').onchange = (e) => saveSettings({ appearance: { accent: e.target.value } }, true).then(render);
    b.querySelectorAll('[data-bg]').forEach(c => c.onclick = () => saveSettings({ appearance: { background: c.dataset.bg } }, true).then(render));
    b.querySelector('#bgUp').onchange = async (e) => { const fd = new FormData(); fd.append('file', e.target.files[0]); try { const r = await api('/api/appearance/background', fd); state.settings = r.settings; applyAppearance(r.settings.appearance); toast('Fond d’écran appliqué', 'success'); render(); } catch (er) { toast(er.message, 'error'); } };
    customBgs(b);
  },
  engines: engines,
  shortcuts: () => { }, about: () => { },
};

function wireActs(b) {
  const tf = b.querySelector('#typeFolders'); if (tf) typeFolders(tf);
  const ins = b.querySelector('#installRow'); if (ins) api('/api/app/install').then(r => ins.classList.toggle('hidden', !r.available)).catch(() => { });
  b.querySelectorAll('[data-act]').forEach(el => el.onclick = async () => {
    const a = el.dataset.act;
    try {
      if (a === 'shortcuts') { const r = await api('/api/app/shortcut', {}); toast(r.ok ? 'Raccourcis créés sur le Bureau et dans le menu Démarrer' : 'Impossible de créer les raccourcis', r.ok ? 'success' : 'error'); }
      if (a === 'install') { el.disabled = true; el.innerHTML = '<span class="spin"></span> Installation…'; try { await api('/api/app/install', {}); toast('MediaExtract est installé : icône sur le Bureau et dans le menu Démarrer', 'success', { duration: 12000 }); } finally { render(); } }
      if (a === 'tour') startTour();
      if (a === 'tortest') { const r = await api('/api/tor-check?port=' + (state.settings.tor_port || 9150)); toast(r.ok ? `Tor répond sur le port ${r.port}` : 'Tor injoignable — ouvrez Tor Browser', r.ok ? 'success' : 'error'); }
      if (a === 'cookiefile') { const r = await pickFiles({ kind: 'cookies' }); if (r && r[0]) { await saveSettings({ cookies_file: r[0] }); render(); } }
      if (a === 'testnotif') { toast('Ceci est une notification MediaExtract', 'success', { actions: [{ label: 'Super !', primary: true, run: () => { } }] }); import('../core.js').then(m => m.chime()); }
      if (a === 'bing') { el.disabled = true; const r = await api('/api/appearance/bing', {}); state.settings = r.settings; applyAppearance(r.settings.appearance); toast('Image du jour : ' + (r.title || ''), 'success'); render(); }
      if (a === 'reset-look') { const r = await api('/api/settings/reset', { section: 'appearance' }); state.settings = r.settings; applyAppearance(r.settings.appearance); render(); }
      if (a === 'opendata') api('/api/app/open-data', {});
      if (a === 'openlogs') api('/api/app/open-logs', {});
      if (a === 'logs') { const r = await api('/api/logs?n=400'); const m = modal({ title: 'Journal de MediaExtract', icon: 'info', size: 'xl', body: `<div class="tiny muted" style="margin-bottom:8px">${esc(r.path)}</div><div class="logbox" style="max-height:62vh">${esc(r.lines.join('\n'))}</div>`, footer: `<button class="btn primary" data-close>Fermer</button>` }); const lb = m.body.querySelector('.logbox'); lb.scrollTop = lb.scrollHeight; }
      if (a === 'reset') { const c = await confirmBox('Réinitialiser', 'Tous les réglages reviendront à leurs valeurs d’origine. Vos fichiers ne sont pas touchés.', { ok: 'Réinitialiser', danger: true }); if (c) { const r = await api('/api/settings/reset', {}); state.settings = r.settings; applyAppearance(r.settings.appearance); render(); toast('Réglages réinitialisés', 'success'); } }
      if (a === 'restart') { await api('/api/app/restart', {}); toast('Redémarrage…', 'info'); }
      if (a === 'quit') { const c = await confirmBox('Quitter MediaExtract', 'Les téléchargements en cours seront interrompus (ils pourront être repris au prochain lancement).', { ok: 'Quitter', danger: true }); if (c) api('/api/app/quit', {}); }
      if (a === 'preset-add') editPreset();
      if (a === 'preset-reset') { const c = await confirmBox('Préréglages d’origine', 'Remplacer vos préréglages par ceux d’origine ?', { ok: 'Remplacer' }); if (c) { const def = (await api('/api/settings/reset', { section: 'presets' })).settings; render(); } }
    } catch (e) { toast(e.message, 'error'); }
  });
}

// ── Préréglages ────────────────────────────────────────────────────────
function presetList(b) {
  const s = state.settings;
  const box = b.querySelector('#presetList');
  box.innerHTML = (s.presets || []).map((p, i) => `<div class="file-chip"><div class="ji" style="width:34px;height:34px;border-radius:10px;display:flex;align-items:center;justify-content:center;background:rgba(var(--accent-rgb),.18);color:var(--accent)">${icon(p.icon || 'star', 17)}</div>
    <div class="grow"><b class="small">${esc(p.name)}</b>${p.id === s.active_preset ? ' <span class="tag accent">actif</span>' : ''}<div class="tiny muted">${p.kind === 'audio' ? 'Audio' : 'Vidéo'} · ${esc((p.container || '').toUpperCase())} · ${p.quality === 'best' ? 'qualité max' : esc(p.quality) + (p.kind === 'audio' ? ' kb/s' : 'p')}${p.desc ? ' · ' + esc(p.desc) : ''}</div></div>
    <button class="btn icon sm ghost" data-pe="${i}" title="Modifier">${icon('edit', 15)}</button><button class="btn icon sm ghost" data-pd="${i}" title="Supprimer" ${s.presets.length < 2 ? 'disabled' : ''}>${icon('trash', 15)}</button></div>`).join('');
  box.querySelectorAll('[data-pe]').forEach(x => x.onclick = () => editPreset(+x.dataset.pe));
  box.querySelectorAll('[data-pd]').forEach(x => x.onclick = async () => {
    const list = s.presets.filter((_, i) => i !== +x.dataset.pd);
    const patch = { presets: list }; if (!list.some(p => p.id === s.active_preset)) patch.active_preset = list[0].id;
    await saveSettings(patch); render();
  });
}

function editPreset(i) {
  const s = state.settings;
  const p = i != null ? Object.assign({}, s.presets[i]) : { id: 'p' + Date.now().toString(36), name: '', icon: 'star', kind: 'video', container: 'mp4', quality: '1080', desc: '' };
  const icons = ['film', 'sparkles', 'phone', 'music', 'disc', 'star', 'zap', 'layers', 'cap', 'globe'];
  const m = modal({ title: i != null ? 'Modifier le préréglage' : 'Nouveau préréglage', icon: 'star',
    body: `<div class="col">
      <label class="field">Nom<input class="input" id="pN" value="${esc(p.name)}" placeholder="ex. Podcasts"></label>
      <div class="field">Icône<div class="row" id="pI">${icons.map(x => `<span class="chip ${x === p.icon ? 'on' : ''}" data-i="${x}" style="padding:7px">${icon(x, 16)}</span>`).join('')}</div></div>
      <div class="row"><label class="field grow">Type<select class="select" id="pK"><option value="video">Vidéo</option><option value="audio">Audio</option></select></label>
        <label class="field grow">Format<select class="select" id="pC"></select></label><label class="field grow">Qualité<select class="select" id="pQ"></select></label></div>
      <label class="field">Description<input class="input" id="pD" value="${esc(p.desc || '')}" placeholder="facultatif"></label></div>`,
    footer: `<button class="btn ghost" data-close>Annuler</button><button class="btn primary" id="pS">${icon('check', 15)} Enregistrer</button>` });
  const K = m.body.querySelector('#pK'), C = m.body.querySelector('#pC'), Q = m.body.querySelector('#pQ');
  const fill = () => {
    const audio = K.value === 'audio';
    C.innerHTML = (audio ? ['mp3', 'm4a', 'flac', 'wav', 'opus', 'ogg'] : ['mp4', 'mkv', 'webm', 'mov', 'avi']).map(x => `<option ${x === p.container ? 'selected' : ''}>${x}</option>`).join('');
    Q.innerHTML = (audio ? [['320', '320 kb/s'], ['256', '256 kb/s'], ['192', '192 kb/s'], ['128', '128 kb/s'], ['best', 'Meilleure']] : [['best', 'Maximale'], ['2160', '4K'], ['1440', '1440p'], ['1080', '1080p'], ['720', '720p'], ['480', '480p'], ['360', '360p']]).map(([v, l]) => `<option value="${v}" ${v === p.quality ? 'selected' : ''}>${l}</option>`).join('');
  };
  K.value = p.kind; fill(); K.onchange = fill;
  m.body.querySelectorAll('#pI [data-i]').forEach(c => c.onclick = () => { p.icon = c.dataset.i; m.body.querySelectorAll('#pI [data-i]').forEach(x => x.classList.toggle('on', x === c)); });
  m.el.querySelector('#pS').onclick = async () => {
    Object.assign(p, { name: m.body.querySelector('#pN').value.trim(), kind: K.value, container: C.value, quality: Q.value, desc: m.body.querySelector('#pD').value.trim() });
    if (!p.name) { toast('Donnez un nom au préréglage', 'error'); return; }
    const list = (s.presets || []).slice(); if (i != null) list[i] = p; else list.push(p);
    await saveSettings({ presets: list }); m.close(); render();
  };
}

// ── Fonds personnalisés ────────────────────────────────────────────────
async function customBgs(b) {
  try {
    const r = await api('/api/appearance/backgrounds');
    const a = state.settings.appearance;
    const box = b.querySelector('#bgCustom');
    box.innerHTML = (r.files || []).map(f => `<div class="bg-thumb ${a.background === 'custom' && a.background_image === f ? 'on' : ''}" data-f="${esc(f)}" style="background-image:url('${withT('/api/appearance/bg/' + encodeURIComponent(f))}')"><span>${f.startsWith('bing_') ? 'Bing ' + f.slice(5, 13).replace(/(\d{4})(\d{2})(\d{2})/, '$3/$2') : 'Mon image'}</span><button class="btn icon sm danger del" data-del="${esc(f)}">${icon('trash', 13)}</button></div>`).join('');
    box.querySelectorAll('[data-f]').forEach(c => c.onclick = (e) => { if (e.target.closest('[data-del]')) return; saveSettings({ appearance: { background: 'custom', background_image: c.dataset.f } }, true).then(render); });
    box.querySelectorAll('[data-del]').forEach(x => x.onclick = async (e) => { e.stopPropagation(); await api(`/api/appearance/bg/${encodeURIComponent(x.dataset.del)}/delete`, {}); if (state.settings.appearance.background_image === x.dataset.del) await saveSettings({ appearance: { background: 'aurora' } }, true); render(); });
  } catch (e) { }
}

// ── Moteurs ────────────────────────────────────────────────────────────
async function engines(b) {
  wireActs(b);
  const box = b.querySelector('#engBox');
  let e, hw = [];
  try { e = await api('/api/engines'); hw = (await api('/api/engines/hw')).encoders || []; } catch (er) { box.innerHTML = esc(er.message); return; }
  const item = (ic, name, okk, detail, extra = '') => `<div class="engine"><div class="ei" style="background:${okk ? 'rgba(34,197,94,.15)' : 'rgba(239,68,68,.15)'};color:${okk ? 'var(--ok)' : 'var(--err)'}">${icon(ic, 19)}</div><div class="grow" style="min-width:0"><b>${name}</b> <span class="tag ${okk ? 'ok' : 'err'}">${okk ? 'opérationnel' : 'absent'}</span><div class="tiny muted ellipsis">${esc(detail || '')}</div></div>${extra}</div>`;
  box.innerHTML = item('download', 'yt-dlp ' + e.ytdlp_version, true, 'Moteur de téléchargement (1 800+ sites)', `<span class="small muted" id="ytLatest"></span><button class="btn sm primary" id="ytUp">${icon('zap', 14)} Mettre à jour</button>`)
    + item('film', 'FFmpeg ' + (e.ffmpeg_version || ''), !!e.ffmpeg, e.ffmpeg || 'Nécessaire pour assembler vidéo + audio, convertir et compresser.')
    + item('cpu', 'Moteur JavaScript ' + (e.node_version || (e.deno ? 'Deno' : '')), !!(e.node || e.deno), (e.node || e.deno || 'Requis par YouTube depuis 2025 : installez Node.js.'))
    + item('globe', 'Microsoft Edge', !!e.edge, e.edge || 'Navigateur intégré indisponible.')
    + item('zap', 'Accélération GPU', hw.length > 0, hw.length ? hw.map(x => ({ nvenc: 'NVIDIA NVENC', qsv: 'Intel Quick Sync', amf: 'AMD AMF' }[x])).join(', ') : 'Aucune — le processeur sera utilisé')
    + item('info', 'Python ' + e.python, true, e.python_exe)
    + `<div class="logbox hidden" id="ytLog" style="margin-top:8px"></div>`;
  const norm = v => String(v || '').split('.').map(x => parseInt(x, 10) || 0).join('.');
  api('/api/engines/latest').then(r => { const el = box.querySelector('#ytLatest'); if (r.ok) el.innerHTML = norm(r.latest) === norm(e.ytdlp_version) ? '<span class="tag ok">à jour</span>' : `<span class="tag warn">${esc(r.latest)} disponible</span>`; }).catch(() => { });
  box.querySelector('#ytUp').onclick = async () => {
    const btn = box.querySelector('#ytUp'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Mise à jour…';
    try { await api('/api/engines/update-ytdlp', {}); } catch (er) { toast(er.message, 'error'); btn.disabled = false; return; }
    on('sse:engine_update', d => {
      if (d.status === 'running') return;
      const lg = box.querySelector('#ytLog'); if (lg) { lg.classList.remove('hidden'); lg.textContent = d.log || ''; }
      btn.disabled = false; btn.innerHTML = d.status === 'done' ? `${icon('retry', 14)} Redémarrer pour appliquer` : `${icon('zap', 14)} Réessayer`;
      if (d.status === 'done') btn.onclick = () => api('/api/app/restart', {});
    });
  };
}
