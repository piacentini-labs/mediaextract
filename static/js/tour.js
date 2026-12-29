// Visite guidée : met en lumière les zones clés de l'interface, étape par étape.
import { go, esc } from './core.js';

export const DEFAULT_TOUR = [
  { view: 'home', sel: '[data-tour=urlbox]', title: 'Collez vos liens ici', text: 'Un seul lien, ou 50 d’un coup (tout un texte copié convient) : MediaExtract trouve chaque lien. Avec plusieurs liens, vous pouvez faire des groupes, chacun avec son dossier.' },
  { view: 'home', sel: '[data-tour=presets]', title: 'Choisissez ce que vous voulez', text: 'Vidéo avec ou sans le son, ou son seul, puis la qualité, le format et les codecs. Les raccourcis en haut à droite règlent tout en un clic.' },
  { view: 'home', sel: '#ticket', title: 'Ce que vous obtiendrez', text: 'Le poids, la définition, les codecs, la compatibilité et le dossier, avant de télécharger. Cliquez sur le dossier pour choisir une clé USB.' },
  { view: 'queue', sel: '[data-tour=nav-queue]', title: 'File d’attente en direct', text: 'Suivez chaque téléchargement : taille reçue / totale, vitesse, temps restant. Pause, reprise, nouvel essai à tout moment.' },
  { view: 'online', sel: '[data-tour=sites]', title: 'Navigateur intégré', text: 'Ouvrez YouTube ou n’importe quel site : un panneau MediaExtract apparaît en bas à droite, avec un bouton sur chaque miniature et « Toute la playlist ».' },
  { view: 'library', sel: '[data-tour=nav-library]', title: 'Bibliothèque & lecteur', text: 'Tous vos fichiers en vignettes, avec lecteur intégré, conversion et compression en un clic.' },
  { view: 'compress', sel: '[data-tour=targets]', title: 'Compression intelligente', text: 'Visez une taille précise (WhatsApp, Discord, e-mail) : MediaExtract calcule tout seul le bon réglage.' },
  { view: 'home', sel: '[data-tour=palette]', title: 'Palette de commandes', text: 'Ctrl+K : tapez ce que vous voulez faire, ou collez un lien. Ctrl+V n’importe où lance aussi l’analyse.' },
  { view: 'home', sel: '[data-tour=mode]', title: 'Mode Simple ou Pro', text: 'Le mode Pro dévoile les options avancées : découpe d’extrait, sous-titres, SponsorBlock, programmation…' },
];

export function startTour(steps = DEFAULT_TOUR) {
  let i = 0;
  const hole = document.createElement('div'); hole.className = 'tour-hole';
  const tip = document.createElement('div'); tip.className = 'tour-tip';
  document.body.append(hole, tip);
  const end = () => { hole.remove(); tip.remove(); document.removeEventListener('keydown', key, true); };
  const key = (e) => { if (e.key === 'Escape') end(); if (e.key === 'ArrowRight') next(1); if (e.key === 'ArrowLeft') next(-1); };
  document.addEventListener('keydown', key, true);
  function next(d) { i += d; if (i < 0) i = 0; if (i >= steps.length) return end(); show(); }
  function show() {
    const s = steps[i];
    if (s.view) go(s.view);
    setTimeout(() => {
      const el = document.querySelector(s.sel);
      const r = el ? el.getBoundingClientRect() : { left: innerWidth / 2 - 100, top: innerHeight / 2 - 40, width: 200, height: 80 };
      if (el) el.scrollIntoView({ block: 'nearest' });
      const pad = 8;
      Object.assign(hole.style, { left: r.left - pad + 'px', top: r.top - pad + 'px', width: r.width + pad * 2 + 'px', height: r.height + pad * 2 + 'px' });
      tip.innerHTML = `<div class="tiny muted" style="margin-bottom:4px">Étape ${i + 1} / ${steps.length}</div><h4>${esc(s.title)}</h4><p>${esc(s.text)}</p>
        <div class="row" style="margin-top:14px"><button class="btn sm ghost" data-a="end">Passer</button><span class="grow"></span>
        ${i ? '<button class="btn sm outline" data-a="prev">Précédent</button>' : ''}<button class="btn sm primary" data-a="next">${i === steps.length - 1 ? 'Terminer' : 'Suivant'}</button></div>`;
      const tw = 340, th = tip.offsetHeight || 170;
      let left = r.left + r.width + 18, top = r.top;
      if (left + tw > innerWidth - 10) { left = Math.max(10, r.left); top = r.top + r.height + 18; }
      if (top + th > innerHeight - 10) top = Math.max(10, r.top - th - 18);
      Object.assign(tip.style, { left: Math.min(left, innerWidth - tw - 10) + 'px', top: top + 'px' });
      tip.querySelector('[data-a=next]').onclick = () => next(1);
      tip.querySelector('[data-a=end]').onclick = end;
      const p = tip.querySelector('[data-a=prev]'); if (p) p.onclick = () => next(-1);
    }, 260);
  }
  show();
}
