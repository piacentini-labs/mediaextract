// Assistant de premier lancement : dossier, thème, mode, presse-papiers.
import { api, state, icon, esc, modal, saveSettings, toast } from './core.js';
import { THEMES } from './theme.js';
import { typeFolders } from './folders.js';
import { startTour } from './tour.js';

export function maybeOnboard() {
  if (state.settings.first_run_done) return;
  let step = 0;
  const m = modal({ title: 'Bienvenue dans MediaExtract', icon: 'sparkles', size: 'wide', footer: ' ' });
  m.el.querySelector('.modal-hd').style.display = 'none';
  const render = () => {
    const s = state.settings;
    const dots = `<div class="dots" style="margin-top:6px">${[0, 1, 2, 3].map(i => `<i class="${i === step ? 'on' : ''}"></i>`).join('')}</div>`;
    let html = '';
    if (step === 0) html = `<div class="onb-step"><div class="onb-art">${icon('download', 48)}</div>
      <h2 style="font-family:var(--font-display);font-size:1.6rem">Bienvenue dans MediaExtract</h2>
      <p class="muted" style="max-width:520px">Téléchargez vidéos et musiques depuis plus de 1 800 sites, plusieurs liens à la fois, directement depuis YouTube grâce au navigateur intégré — puis convertissez et compressez en un clic.</p>
      <div class="grid3" style="width:100%;margin-top:8px">
        ${[['link', 'Plusieurs liens', 'Collez tout un texte : chaque lien est trouvé'], ['globe', 'Boutons dans YouTube', 'Vidéo, MP3 ou playlist entière en un clic'], ['zap', 'Suivi en direct', 'Taille, vitesse et temps restant']].map(([i, t, d]) =>
        `<div class="card tight glass" style="margin:0;text-align:left"><div style="color:var(--accent)">${icon(i, 22)}</div><b style="display:block;margin-top:6px">${t}</b><small class="muted">${d}</small></div>`).join('')}
      </div></div>`;
    if (step === 1) html = `<div class="onb-step"><div class="onb-art">${icon('folderOpen', 46)}</div><h2 style="font-family:var(--font-display)">Où ranger vos fichiers ?</h2>
      <p class="muted">Chaque type de fichier va dans son dossier habituel. Vous pourrez toujours choisir une clé USB ou un autre dossier pour une commande.</p>
      <div id="onbFolders" style="width:100%;max-width:620px;text-align:left"></div></div>`;
    if (step === 2) html = `<div class="onb-step"><div class="onb-art">${icon('palette', 46)}</div><h2 style="font-family:var(--font-display)">Votre style</h2>
      <div class="theme-grid" style="width:100%">${THEMES.map(t => `<div class="theme-card ${s.appearance.theme === t.id ? 'on' : ''}" data-theme-id="${t.id}"><div class="tc-prev" style="background:linear-gradient(135deg,${t.c[0]},${t.c[0]} 40%,${t.c[1]}55,${t.c[2]}66)"><i style="background:${t.c[1]}"></i><i style="background:${t.c[2]}"></i></div><div class="tc-n">${t.name}</div></div>`).join('')}</div></div>`;
    if (step === 3) html = `<div class="onb-step"><div class="onb-art">${icon('sliders', 46)}</div><h2 style="font-family:var(--font-display)">Dernières préférences</h2>
      <div style="width:100%;max-width:560px;text-align:left">
        <div class="srow"><div class="sl"><b>Mode d’affichage</b><small>Simple : l’essentiel. Pro : découpe, sous-titres, SponsorBlock, programmation…</small></div>
          <div class="sc"><div class="seg" id="onbMode"><button data-v="simple" class="${s.mode !== 'pro' ? 'on' : ''}">Simple</button><button data-v="pro" class="${s.mode === 'pro' ? 'on' : ''}">Pro</button></div></div></div>
        <div class="srow"><div class="sl"><b>Presse-papiers intelligent</b><small>Quand vous copiez un lien vidéo n’importe où, MediaExtract propose de le télécharger.</small></div>
          <div class="sc"><label class="toggle"><input type="checkbox" id="onbClip" ${s.clipboard_mode !== 'off' ? 'checked' : ''}><i></i></label></div></div>
        <div class="srow"><div class="sl"><b>Notifications Windows</b><small>Être prévenu à la fin d’un téléchargement quand la fenêtre est en arrière-plan.</small></div>
          <div class="sc"><label class="toggle"><input type="checkbox" id="onbNotif" ${s.notify_windows !== false ? 'checked' : ''}><i></i></label></div></div>
      </div></div>`;
    m.body.innerHTML = html + dots;
    m.footer.innerHTML = `${step ? '<button class="btn ghost" data-a="prev">Retour</button>' : '<button class="btn ghost" data-a="skip">Passer</button>'}<span class="grow"></span>
      <button class="btn primary lg" data-a="next">${step === 3 ? 'Commencer' : 'Continuer'} ${icon('chevronRight', 16)}</button>`;
    m.footer.querySelector('[data-a=next]').onclick = async () => { if (step < 3) { step++; render(); } else finish(true); };
    const prev = m.footer.querySelector('[data-a=prev]'); if (prev) prev.onclick = () => { step--; render(); };
    const skip = m.footer.querySelector('[data-a=skip]'); if (skip) skip.onclick = () => finish(false);
    const br = m.body.querySelector('#onbFolders');
    if (br) typeFolders(br);
    m.body.querySelectorAll('[data-theme-id]').forEach(c => c.onclick = async () => { await saveSettings({ appearance: { theme: c.dataset.themeId } }, true); render(); });
    m.body.querySelectorAll('#onbMode button').forEach(b => b.onclick = async () => { await saveSettings({ mode: b.dataset.v }, true); render(); });
    const clip = m.body.querySelector('#onbClip'); if (clip) clip.onchange = () => saveSettings({ clipboard_mode: clip.checked ? 'notify' : 'off' }, true);
    const notif = m.body.querySelector('#onbNotif'); if (notif) notif.onchange = () => saveSettings({ notify_windows: notif.checked }, true);
  };
  const finish = async (tour) => {
    await saveSettings({ first_run_done: true }, true);
    m.close();
    if (tour) { toast('C’est parti ! Petite visite guidée de 30 secondes…', 'success'); setTimeout(() => startTour(), 600); }
  };
  render();
}
