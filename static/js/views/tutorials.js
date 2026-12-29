// Vue « Tutoriels » : guides intégrés, FAQ, visite guidée et tutoriels personnels (texte + vidéo).
import { api, icon, esc, toast, go, modal, confirmBox, mediaUrl } from '../core.js';
import { startTour } from '../tour.js';
import { pickFiles } from '../folders.js';

const CATS = ['Tous', 'Bien démarrer', 'Téléchargement', 'Navigateur intégré', 'Outils', 'Personnalisation', 'Dépannage', 'Mes tutoriels'];
const BUILTIN = [
  { id: 'first', cat: 'Bien démarrer', icon: 'download', time: '1 min', level: 'Débutant', title: 'Votre premier téléchargement', desc: 'Copier un lien, le coller, choisir la qualité.', go: 'home',
    steps: [['Copiez le lien', 'Sur YouTube (ou un autre site), copiez l’adresse de la vidéo : clic droit sur la barre d’adresse › Copier, ou bouton « Partager » › « Copier le lien ».'],
      ['Collez-le dans MediaExtract', 'Ouvrez « Télécharger » et collez avec Ctrl+V. Astuce : Ctrl+V fonctionne n’importe où dans la fenêtre, l’analyse démarre seule.'],
      ['Choisissez', 'Vidéo + son, vidéo sans le son ou son seul ; puis la qualité (chaque tuile affiche son poids), le format et les codecs.'],
      ['Vérifiez « À la sortie »', 'Le bandeau du bas annonce le poids, la définition, les codecs et les appareils compatibles. Le bouton dossier change la destination.'],
      ['Téléchargez', 'Cliquez « Télécharger ». Suivez la progression en direct dans « File d’attente » : taille reçue, vitesse, temps restant.']] },
  { id: 'multi', cat: 'Téléchargement', icon: 'link', time: '1 min', level: 'Débutant', title: 'Plusieurs liens en même temps', desc: '50 liens, plusieurs dossiers, 1 à 10 à la fois.', go: 'home',
    steps: [['Rassemblez vos liens', 'Copiez plusieurs liens, un par ligne — ou copiez directement un e-mail, un message ou une page web qui en contient.'],
      ['Collez dans la grande zone', 'Tous les liens sont trouvés et les doublons ignorés. « Lire les titres et les poids » affiche le nom de chaque vidéo et le total.'],
      ['Faites des groupes', '« Nouveau groupe », puis choisissez son dossier et son format : par exemple la musique en MP3 sur une clé USB, les vidéos sur l’ordinateur. Astuce : dans le texte collé, une ligne « # Musique > E:\\Voiture » crée le groupe et son dossier.'],
      ['Choisissez le rythme', 'L’un après l’autre, 3, 5 ou 10 à la fois. La file continue pendant que vous utilisez le reste de l’application.']] },
  { id: 'playlist', cat: 'Téléchargement', icon: 'layers', time: '2 min', level: 'Débutant', title: 'Une playlist ou une chaîne entière', desc: 'Toute la playlist, ou seulement les vidéos choisies.', go: 'home',
    steps: [['Collez le lien de la playlist', 'Lien contenant « list= », ou lien d’une chaîne (youtube.com/@nom). Si vous collez une vidéo d’une playlist, un bandeau propose la playlist complète.'],
      ['Sélectionnez', 'Toutes les vidéos sont cochées. Décochez celles à ignorer, ou filtrez par titre.'],
      ['Téléchargez', '« Télécharger la sélection » : chaque vidéo devient un élément de la file, rangé dans un sous-dossier au nom de la playlist et numéroté dans l’ordre.']] },
  { id: 'browser', cat: 'Navigateur intégré', icon: 'globe', time: '2 min', level: 'Débutant', title: 'Télécharger directement depuis YouTube', desc: 'Les boutons MediaExtract dans les pages.', go: 'online',
    steps: [['Ouvrez le navigateur intégré', 'Onglet « Navigateur » › cliquez sur YouTube. Une vraie fenêtre de navigation s’ouvre (avec onglets et barre d’adresse).'],
      ['Le panneau MediaExtract', 'En bas à droite de chaque page : choisissez la qualité et le format, puis « Cette vidéo », « MP3 » ou « Toute la playlist ».'],
      ['Les boutons sur les miniatures', 'Survolez n’importe quelle miniature YouTube (accueil, recherche, chaîne) : un bouton « MediaExtract » apparaît. Un clic = ajouté à la file, sans même ouvrir la vidéo.'],
      ['Raccourci', 'Sur une page vidéo, Alt+D lance le téléchargement immédiatement.']] },
  { id: 'login', cat: 'Navigateur intégré', icon: 'lock', time: '1 min', level: 'Intermédiaire', title: 'Vidéos privées, réservées ou soumises à l’âge', desc: 'Utiliser votre connexion au site.', go: 'online',
    steps: [['Connectez-vous une fois', 'Dans le navigateur intégré, connectez-vous normalement au site (YouTube, Facebook, Instagram…).'],
      ['Téléchargez', 'MediaExtract utilise automatiquement cette session pour les téléchargements de ce site. Rien d’autre à faire.'],
      ['Confidentialité', 'Les connexions restent sur votre PC, dans un profil dédié. « Tout déconnecter » dans l’onglet Navigateur efface tout.']] },
  { id: 'mp3', cat: 'Téléchargement', icon: 'music', time: '1 min', level: 'Débutant', title: 'Extraire la musique en MP3', desc: 'Pochette et titre intégrés automatiquement.', go: 'home',
    steps: [['Préréglage Musique MP3', 'Sélectionnez « Musique MP3 » : pochette et titre inclus. Le fichier va dans votre dossier Musique.'],
      ['Ou « Son seul »', 'Choisissez vous-même MP3, M4A, FLAC, WAV, Opus, OGG ou le son d’origine, et le débit.'],
      ['Albums découpés', 'Mode Pro › « Un fichier par chapitre » : une compilation devient un fichier par morceau.']] },
  { id: 'cut', cat: 'Téléchargement', icon: 'scissors', time: '1 min', level: 'Intermédiaire', title: 'Ne télécharger qu’un extrait', desc: 'Économisez temps et espace disque.', go: 'home',
    steps: [['Passez en mode Pro', 'En bas du menu de gauche : « Pro ».'], ['Activez « Garder un extrait »', 'Indiquez le début et la fin (ex. 1:30 → 2:45).'], ['Téléchargez', 'Seule cette partie est récupérée et enregistrée, marquée « [extrait] ».']] },
  { id: 'schedule', cat: 'Téléchargement', icon: 'calendar', time: '1 min', level: 'Intermédiaire', title: 'Programmer un téléchargement', desc: 'La nuit, ou en heures creuses.', go: 'home',
    steps: [['Mode Pro › « Programmer »', 'Choisissez la date et l’heure de démarrage.'], ['Ajoutez vos liens', 'Ils attendent dans la file avec l’étiquette « Programmé ».'], ['Laissez MediaExtract ouvert', 'Le téléchargement démarre tout seul à l’heure prévue.']] },
  { id: 'clip', cat: 'Bien démarrer', icon: 'clipboard', time: '30 s', level: 'Débutant', title: 'Le presse-papiers intelligent', desc: 'Copiez un lien n’importe où : MediaExtract le propose.', go: 'settings',
    steps: [['Copiez un lien vidéo', 'Depuis votre navigateur habituel, un e-mail, WhatsApp Web…'], ['Une notification apparaît', '« Lien copié détecté » avec les boutons Télécharger / Analyser.'], ['Mode automatique', 'Paramètres › Notifications : « Télécharger automatiquement » ajoute chaque lien copié sans rien demander.']] },
  { id: 'convert', cat: 'Outils', icon: 'convert', time: '1 min', level: 'Débutant', title: 'Convertir une vidéo ou un son', desc: 'MP4, MKV, MP3, FLAC, GIF animé…', go: 'convert',
    steps: [['Ajoutez des fichiers', '« Parcourir… » ou « Depuis la bibliothèque » — plusieurs à la fois.'], ['Choisissez le format', 'Vidéo, audio, ou GIF animé (largeur, images/s, début/fin réglables).'], ['Convertissez', 'Progression réelle en %, vitesse et temps restant. L’historique se vide d’un clic, avec ou sans les fichiers produits.']] },
  { id: 'compress', cat: 'Outils', icon: 'compress', time: '1 min', level: 'Débutant', title: 'Compresser pour WhatsApp, Discord, e-mail', desc: 'Visez une taille, MediaExtract fait le reste.', go: 'compress',
    steps: [['Ajoutez la vidéo', 'L’estimation de taille s’affiche aussitôt.'], ['Choisissez la cible', 'WhatsApp (16 Mo), Discord (10 Mo), E-mail (20 Mo) ou une taille personnalisée.'], ['Compressez', 'Encodage en 2 passes pour respecter la taille précisément. Carte graphique utilisée si disponible.']] },
  { id: 'subs', cat: 'Outils', icon: 'rss', time: '1 min', level: 'Intermédiaire', title: 'S’abonner à une chaîne', desc: 'Les nouveautés arrivent toutes seules.', go: 'subs',
    steps: [['Collez le lien de la chaîne', 'Exemple : https://www.youtube.com/@NASA'], ['Réglez', 'Préréglage, fréquence de vérification, et éventuellement les N dernières vidéos à récupérer tout de suite.'], ['C’est tout', 'Chaque nouvelle vidéo est téléchargée automatiquement tant que MediaExtract est ouvert.']] },
  { id: 'look', cat: 'Personnalisation', icon: 'palette', time: '1 min', level: 'Débutant', title: 'Thèmes, fonds d’écran et transparence', desc: 'Faites de MediaExtract votre outil.', go: 'settings',
    steps: [['Paramètres › Apparence', '8 thèmes de couleurs, couleur d’accent libre.'], ['Fond d’écran', 'Fonds animés intégrés, votre propre image, ou l’image du jour Bing renouvelée chaque jour.'], ['Effet verre', 'Réglez l’opacité des panneaux, le flou, l’assombrissement du fond, les arrondis et la taille du texte. Tout s’applique en direct.']] },
  { id: 'trouble', cat: 'Dépannage', icon: 'wand', time: '2 min', level: 'Tous', title: 'Un téléchargement échoue ?', desc: 'Les 4 solutions qui marchent.', go: 'settings',
    steps: [['Mettez à jour le moteur', 'Paramètres › Moteurs › « Mettre à jour yt-dlp ». Les sites changent souvent : c’est la solution n°1.'], ['Connectez-vous', 'Vidéo privée / soumise à l’âge : connectez-vous au site dans le Navigateur intégré.'], ['Changez la qualité', '« Format non disponible » : choisissez « Maximale ».'], ['Consultez le journal', 'File d’attente › ⋮ › « Journal détaillé » : le message exact du site.']] },
];
const FAQ = [
  ['Pourquoi Windows bloquait-il MediaExtract.exe ?', 'Le « Contrôle intelligent des applications » (Smart App Control) de Windows 11 bloque tout programme non signé par un certificat reconnu. MediaExtract est lancé par Python (signé par la Python Software Foundation) et s’affiche dans Microsoft Edge (signé par Microsoft) : il n’est donc pas concerné.'],
  ['Une fenêtre noire (invite de commande) peut-elle encore apparaître ?', 'Non. Tous les programmes internes (FFmpeg, PowerShell, Node.js…) sont lancés en mode invisible, y compris à l’ouverture des documents et des dossiers.'],
  ['Où sont mes fichiers ?', 'Les vidéos dans Vidéos, le son dans Musique, les images dans Images. Le dossier exact est écrit sur chaque téléchargement ; « Afficher le fichier » l’ouvre. Modifiable dans Paramètres › Général.'],
  ['Que se passe-t-il si je ferme la fenêtre pendant un téléchargement ?', 'Par défaut, les téléchargements en cours se terminent en arrière-plan, puis MediaExtract se ferme (notification Windows à la fin). Réglable dans Paramètres › Général.'],
  ['Est-ce légal ?', 'Télécharger pour un usage privé du contenu dont vous avez les droits, ou du contenu libre, est généralement autorisé. Respectez les conditions des sites et le droit d’auteur.'],
  ['Comment tout remettre à zéro ?', 'Paramètres › Données & sauvegarde › « Réinitialiser ». Vos fichiers téléchargés ne sont jamais supprimés.'],
];

let root, cat = 'Tous', q = '', mine = [];

const view = {
  id: 'tutorials', title: 'Tutoriels', icon: 'cap', sub: 'Guides pas-à-pas, questions fréquentes et vos propres tutoriels',
  mount(el) {
    root = el;
    el.innerHTML = `
      <div class="card glass hero"><div class="row" style="align-items:center">
        <div class="grow"><h1 style="font-size:1.45rem">Apprenez en <em>2 minutes</em></h1><div class="small muted" style="margin-top:4px">Des guides courts, une visite guidée interactive, et un espace pour vos propres tutoriels (texte, vidéo).</div></div>
        <button class="btn primary lg" id="tTour">${icon('wand', 17)} Visite guidée</button><button class="btn outline lg" id="tAdd">${icon('plus', 17)} Ajouter un tutoriel</button></div>
        <div class="row" style="margin-top:16px"><input class="input" id="tQ" placeholder="Rechercher un tutoriel…" style="max-width:320px"><div class="row" id="tCats">${CATS.map(c => `<span class="chip ${c === cat ? 'on' : ''}" data-c="${c}">${c}</span>`).join('')}</div></div>
      </div>
      <div id="tGrid" class="tut-cards"></div>
      <div class="card glass faq" style="margin-top:var(--gap)"><div class="card-hd"><div class="grow"><div class="card-title">Questions fréquentes</div></div>${icon('info', 20)}</div>
        ${FAQ.map(([qq, a]) => `<details><summary>${icon('chevronRight', 15)} ${esc(qq)}</summary><p>${esc(a)}</p></details>`).join('')}</div>`;
    el.querySelector('#tTour').onclick = () => startTour();
    el.querySelector('#tAdd').onclick = () => edit();
    el.querySelector('#tQ').oninput = e => { q = e.target.value.toLowerCase(); render(); };
    el.querySelectorAll('[data-c]').forEach(c => c.onclick = () => { cat = c.dataset.c; el.querySelectorAll('[data-c]').forEach(x => x.classList.toggle('on', x === c)); render(); });
  },
  async show() { await loadMine(); render(); },
};
export default view;

async function loadMine() { try { mine = await api('/api/tutorials'); } catch (e) { mine = []; } }

function render() {
  const all = BUILTIN.map(t => Object.assign({ builtin: true }, t)).concat(mine.map(t => ({ id: t.id, cat: 'Mes tutoriels', icon: t.icon || 'book', title: t.title, desc: (t.content || '').replace(/[#*_`>-]/g, '').slice(0, 90), time: t.video ? 'vidéo' : 'texte', level: t.category || 'Perso', mine: t })));
  const list = all.filter(t => (cat === 'Tous' || t.cat === cat) && (!q || (t.title + ' ' + t.desc).toLowerCase().includes(q)));
  const grid = root.querySelector('#tGrid');
  grid.innerHTML = list.map(t => `<div class="tut glass" data-id="${esc(t.id)}"><div class="row" style="align-items:flex-start"><div class="ti">${icon(t.icon, 22)}</div><span class="grow"></span>${t.mine ? `<button class="btn icon sm ghost" data-ed title="Modifier">${icon('edit', 14)}</button>` : ''}</div>
      <h3>${esc(t.title)}</h3><p>${esc(t.desc)}</p><div class="tm"><span class="tag">${icon('clock', 11)} ${esc(t.time)}</span><span class="tag ${t.mine ? 'accent' : ''}">${esc(t.mine ? 'Mon tutoriel' : t.level)}</span><span class="tag">${esc(t.cat)}</span></div></div>`).join('')
    + (cat === 'Mes tutoriels' || cat === 'Tous' ? `<div class="tut glass" data-add style="align-items:center;justify-content:center;text-align:center;border-style:dashed"><div class="ti">${icon('plus', 22)}</div><h3>Ajouter un tutoriel</h3><p>Texte, étapes, vidéo locale ou YouTube</p></div>` : '');
  grid.querySelectorAll('.tut[data-id]').forEach(c => {
    const t = all.find(x => x.id === c.dataset.id);
    c.onclick = (e) => { if (e.target.closest('[data-ed]')) { e.stopPropagation(); edit(t.mine); return; } t.mine ? openMine(t.mine) : openBuiltin(t); };
  });
  const add = grid.querySelector('[data-add]'); if (add) add.onclick = () => edit();
}

function openBuiltin(t) {
  const m = modal({ title: t.title, icon: t.icon, size: 'wide',
    body: `<p class="muted" style="margin-bottom:14px">${esc(t.desc)}</p><div class="steps">${t.steps.map(([h, p]) => `<div class="step"><div><b>${esc(h)}</b><p>${esc(p)}</p></div></div>`).join('')}</div>`,
    footer: `<button class="btn ghost" data-close>Fermer</button><button class="btn primary" id="tTry">${icon('zap', 15)} Essayer maintenant</button>` });
  m.el.querySelector('#tTry').onclick = () => { m.close(); go(t.go); };
}

function videoEmbed(v) {
  if (!v) return '';
  const yt = /(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/)([\w-]{11})/.exec(v);
  if (yt) return `<iframe class="video-frame" src="https://www.youtube-nocookie.com/embed/${yt[1]}" allow="encrypted-media; picture-in-picture" allowfullscreen></iframe>`;
  const vm = /vimeo\.com\/(\d+)/.exec(v);
  if (vm) return `<iframe class="video-frame" src="https://player.vimeo.com/video/${vm[1]}" allow="fullscreen; picture-in-picture" allowfullscreen></iframe>`;
  if (/^https?:/.test(v)) return `<video class="video-frame" src="${esc(v)}" controls></video>`;
  return `<video class="video-frame" src="${esc(mediaUrl(v))}" controls></video>`;
}

function md(s) {
  const lines = esc(s || '').split('\n'); let out = '', list = null;
  const inline = x => x.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>').replace(/`(.+?)`/g, '<code>$1</code>');
  for (const l of lines) {
    const ul = /^\s*[-*]\s+(.*)/.exec(l), ol = /^\s*\d+[.)]\s+(.*)/.exec(l);
    if (ul || ol) { const t = ul ? 'ul' : 'ol'; if (list !== t) { if (list) out += `</${list}>`; out += `<${t}>`; list = t; } out += `<li>${inline((ul || ol)[1])}</li>`; continue; }
    if (list) { out += `</${list}>`; list = null; }
    const h = /^(#{1,3})\s+(.*)/.exec(l);
    if (h) out += `<h${h[1].length + 1}>${inline(h[2])}</h${h[1].length + 1}>`; else if (l.trim()) out += `<p>${inline(l)}</p>`;
  }
  return out + (list ? `</${list}>` : '');
}

function openMine(t) {
  const m = modal({ title: t.title, icon: t.icon || 'book', size: 'wide',
    body: `${videoEmbed(t.video)}<div class="md" style="margin-top:12px">${md(t.content)}</div>`,
    footer: `<button class="btn danger" id="tDel">${icon('trash', 15)} Supprimer</button><span class="grow"></span><button class="btn outline" id="tEd">${icon('edit', 15)} Modifier</button><button class="btn primary" data-close>Fermer</button>` });
  m.el.querySelector('#tEd').onclick = () => { m.close(); edit(t); };
  m.el.querySelector('#tDel').onclick = async () => { const c = await confirmBox('Supprimer ce tutoriel', t.title, { ok: 'Supprimer', danger: true }); if (c) { await api(`/api/tutorials/${t.id}/delete`, {}); m.close(); await loadMine(); render(); toast('Tutoriel supprimé', 'success'); } };
}

function edit(t = {}) {
  const icons = ['book', 'download', 'globe', 'music', 'film', 'convert', 'compress', 'wand', 'star', 'cap'];
  let ic = t.icon || 'book';
  const m = modal({ title: t.id ? 'Modifier le tutoriel' : 'Nouveau tutoriel', icon: 'edit', size: 'wide',
    body: `<div class="col">
      <label class="field">Titre<input class="input" id="eT" value="${esc(t.title || '')}" placeholder="ex. Télécharger les cours de ma formation"></label>
      <div class="row"><label class="field grow">Catégorie / niveau<input class="input" id="eC" value="${esc(t.category || '')}" placeholder="ex. Débutant, Famille, Travail…"></label>
        <div class="field">Icône<div class="row" id="eI">${icons.map(i => `<span class="chip ${i === ic ? 'on' : ''}" data-i="${i}" style="padding:7px">${icon(i, 16)}</span>`).join('')}</div></div></div>
      <label class="field">Vidéo (facultatif) — lien YouTube / Vimeo, ou fichier sur ce PC
        <div class="row" style="flex-wrap:nowrap"><input class="input" id="eV" value="${esc(t.video || '')}" placeholder="https://youtu.be/… ou C:\\Vidéos\\tuto.mp4"><button class="btn outline" id="eVB">${icon('folderOpen', 15)} Parcourir</button></div></label>
      <label class="field">Contenu — mise en forme simple : # Titre, - liste, 1. étape, **gras**
        <textarea class="textarea" id="eX" rows="10" placeholder="# Objectif&#10;1. Première étape&#10;2. Deuxième étape&#10;**Astuce :** …">${esc(t.content || '')}</textarea></label>
    </div>`,
    footer: `<button class="btn ghost" data-close>Annuler</button><button class="btn primary" id="eS">${icon('check', 15)} Enregistrer</button>` });
  m.body.querySelectorAll('#eI [data-i]').forEach(c => c.onclick = () => { ic = c.dataset.i; m.body.querySelectorAll('#eI [data-i]').forEach(x => x.classList.toggle('on', x === c)); });
  m.body.querySelector('#eVB').onclick = async () => { const r = await pickFiles({ kind: 'video' }); if (r && r[0]) m.body.querySelector('#eV').value = r[0]; };
  m.el.querySelector('#eS').onclick = async () => {
    const data = { id: t.id, title: m.body.querySelector('#eT').value.trim(), category: m.body.querySelector('#eC').value.trim(), video: m.body.querySelector('#eV').value.trim(), content: m.body.querySelector('#eX').value, icon: ic };
    if (!data.title) { toast('Donnez un titre au tutoriel', 'error'); return; }
    await api('/api/tutorials', data);
    m.close(); await loadMine(); cat = 'Mes tutoriels';
    root.querySelectorAll('[data-c]').forEach(x => x.classList.toggle('on', x.dataset.c === cat));
    render(); toast('Tutoriel enregistré', 'success');
  };
}
