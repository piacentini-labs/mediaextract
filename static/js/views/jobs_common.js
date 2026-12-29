// Éléments communs à Conversion et Compresseur : sélection de fichiers + liste des tâches avec historique.
import { api, state, on, icon, esc, toast, basename, thumbUrl, confirmBox, modal, openFile, reveal, ago, fmtSize } from '../core.js';
import { pickFiles } from '../folders.js';

// ── Sélection de fichiers ──────────────────────────────────────────────
export function fileSelector(box, { kind = 'media', onChange }) {
  const files = [];
  const render = () => {
    box.innerHTML = (files.length ? files.map((f, i) => `<div class="file-chip"><div class="thumb"><img src="${esc(thumbUrl(f))}" loading="lazy" onerror="this.remove()"></div>
        <div class="grow" style="min-width:0"><div class="small bold ellipsis" title="${esc(f)}">${esc(basename(f))}</div><div class="tiny muted ellipsis">${esc(f)}</div></div>
        <button class="btn icon sm ghost" data-rm="${i}" title="Retirer">${icon('x', 14)}</button></div>`).join('')
      : `<div class="empty" style="padding:26px 10px"><div class="ico">${icon(kind === 'video' ? 'film' : 'library', 26)}</div><div class="small">Aucun fichier sélectionné</div></div>`)
      + `<div class="row" style="margin-top:10px"><button class="btn outline" data-browse>${icon('folderOpen', 15)} Parcourir…</button><button class="btn outline" data-lib>${icon('library', 15)} Depuis la bibliothèque</button>${files.length ? `<button class="btn ghost right" data-clear>${icon('trash', 14)} Vider</button>` : ''}</div>`;
    box.querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { files.splice(+b.dataset.rm, 1); render(); onChange(files); });
    box.querySelector('[data-browse]').onclick = async () => {
      add(await pickFiles({ kind }) || []);
    };
    box.querySelector('[data-lib]').onclick = () => pickFromLibrary(kind, add);
    const c = box.querySelector('[data-clear]'); if (c) c.onclick = () => { files.length = 0; render(); onChange(files); };
  };
  const add = (list) => { list.forEach(f => { if (f && !files.includes(f)) files.push(f); }); render(); onChange(files); };
  render();
  return { add, files, set: (l) => { files.length = 0; add(l); } };
}

async function pickFromLibrary(kind, add) {
  const r = await api('/api/files');
  const list = (r.files || []).filter(f => kind === 'video' ? f.is_video : (f.is_video || f.is_audio));
  const sel = new Set();
  const m = modal({ title: 'Choisir dans la bibliothèque', icon: 'library', size: 'wide',
    body: list.length ? `<input class="input sm" id="pf" placeholder="Filtrer…" style="margin-bottom:10px"><div class="lib-list scroll" style="max-height:55vh;overflow:auto">${list.map((f, i) => `<label class="lrow" data-i="${i}"><input type="checkbox" data-i="${i}" style="accent-color:var(--accent)"><div class="thumb"><img src="${esc(thumbUrl(f.path))}" loading="lazy" onerror="this.remove()"></div><span class="ext">${esc(f.ext)}</span><span class="grow ellipsis">${esc(f.rel)}</span><span class="small muted">${esc(f.size_str)}</span></label>`).join('')}</div>`
      : `<div class="empty"><div class="ico">${icon('library', 26)}</div><h3>Aucun fichier compatible</h3></div>`,
    footer: `<button class="btn ghost" data-close>Annuler</button><button class="btn primary" id="pfok">${icon('check', 15)} Ajouter</button>` });
  m.body.querySelectorAll('input[type=checkbox]').forEach(cb => cb.onchange = () => cb.checked ? sel.add(+cb.dataset.i) : sel.delete(+cb.dataset.i));
  const pf = m.body.querySelector('#pf'); if (pf) pf.oninput = () => m.body.querySelectorAll('.lrow').forEach(row => row.style.display = list[+row.dataset.i].rel.toLowerCase().includes(pf.value.toLowerCase()) ? '' : 'none');
  m.el.querySelector('#pfok').onclick = () => { add([...sel].map(i => list[i].path)); m.close(); };
}

// ── Liste des tâches + historique ──────────────────────────────────────
export function jobList(box, kind) {
  const render = () => {
    const jobs = [...state.jobs.values()].filter(j => j.kind === kind).sort((a, b) => (b.created || 0) - (a.created || 0));
    const running = jobs.filter(j => ['queued', 'running'].includes(j.status));
    const hist = jobs.filter(j => !['queued', 'running'].includes(j.status));
    const row = (j) => {
      const st = { queued: ['En attente', 'tag'], running: ['En cours', 'tag accent'], done: ['Terminé', 'tag ok'], error: ['Erreur', 'tag err'], cancelled: ['Annulé', 'tag'] }[j.status] || [j.status, 'tag'];
      const pc = j.status === 'done' ? 'done' : j.status === 'error' ? 'err' : j.status === 'running' ? '' : 'idle';
      return `<div class="job glass" data-id="${j.id}"><div class="ji">${icon(kind === 'convert' ? (j.params && j.params.format === 'gif' ? 'image' : 'convert') : 'compress', 19)}</div>
        <div class="grow" style="min-width:0">
          <div class="row" style="flex-wrap:nowrap"><b class="small ellipsis grow" title="${esc(j.source)}">${esc(j.name)}</b><span class="${st[1]}">${st[0]}</span></div>
          <div class="tiny muted" style="margin:3px 0 6px">${esc(j.title)}${j.source_size ? ' · ' + esc(j.source_size) : ''}${j.output_size ? ' → <b style="color:var(--text)">' + esc(j.output_size) + '</b>' : ''}${j.reduction != null ? ` <span class="tag ok">−${String(j.reduction).replace('.', ',')} %</span>` : ''}${j.finished ? ' · ' + ago(j.finished) : ''}</div>
          ${j.status === 'running' || j.status === 'queued' ? `<div class="progress ${pc}"><i style="width:${j.progress || 0}%"></i></div><div class="dq-stats" style="margin-top:4px"><span class="pct">${(j.progress || 0).toFixed(1).replace('.', ',')} %</span><span>${esc(j.speed || '')}</span><span>${j.eta ? 'reste ' + esc(j.eta) : ''}</span></div>` : ''}
          ${j.error ? `<div class="dq-err">${esc(j.error)}</div>` : ''}
        </div>
        <div class="dq-acts">
          ${j.status === 'done' ? `<button class="btn icon sm ghost" data-a="open" title="Ouvrir">${icon('play', 16)}</button><button class="btn icon sm ghost" data-a="reveal" title="Afficher dans le dossier">${icon('folder', 16)}</button>` : ''}
          ${['queued', 'running'].includes(j.status) ? `<button class="btn icon sm ghost" data-a="cancel" title="Annuler">${icon('x', 16)}</button>` : `<button class="btn icon sm ghost" data-a="del" title="Supprimer de l’historique">${icon('trash', 16)}</button>`}
        </div></div>`;
    };
    box.innerHTML = `
      ${running.length ? `<div class="group-hd">${icon('zap', 14)} En cours (${running.length})</div>${running.map(row).join('')}` : ''}
      <div class="row" style="margin:18px 2px 8px"><div class="group-hd" style="margin:0">${icon('clock', 14)} Historique (${hist.length})</div><span class="grow"></span>
        ${hist.length ? `<button class="btn sm danger" data-clear>${icon('trash', 14)} Effacer l’historique</button>` : ''}</div>
      ${hist.length ? hist.map(row).join('') : `<div class="small muted" style="padding:6px 2px">Aucune tâche terminée pour l’instant.</div>`}`;
    box.querySelectorAll('.job').forEach(r => r.querySelectorAll('[data-a]').forEach(b => b.onclick = () => act(r.dataset.id, b.dataset.a)));
    const cl = box.querySelector('[data-clear]');
    if (cl) cl.onclick = async () => {
      const c = await confirmBox('Effacer l’historique', `Retirer les ${hist.length} tâche(s) terminée(s) de l’historique ?`, { ok: 'Effacer', danger: true, check: 'Mettre aussi les fichiers produits à la corbeille' });
      if (!c) return;
      const r = await api('/api/jobs/clear', { kind, delete_outputs: c.checked });
      hist.forEach(j => state.jobs.delete(j.id));
      toast(`${r.cleared} élément(s) effacé(s)${c.checked ? ' — fichiers à la corbeille' : ''}`, 'success');
      render();
    };
  };
  const act = async (id, a) => {
    const j = state.jobs.get(id);
    if (a === 'open') openFile(j.output);
    if (a === 'reveal') reveal(j.output);
    if (a === 'cancel') { await api(`/api/jobs/${id}/cancel`, {}); toast('Tâche annulée', 'info'); }
    if (a === 'del') {
      const c = await confirmBox('Supprimer de l’historique', j.name, { ok: 'Supprimer', danger: true, check: j.output ? 'Mettre aussi le fichier produit à la corbeille' : '' });
      if (!c) return;
      await api(`/api/jobs/${id}/delete`, { delete_output: c.checked });
      state.jobs.delete(id); render();
    }
  };
  let t = null;
  on('jobs', () => { clearTimeout(t); t = setTimeout(render, 120); });
  render();
  return { render };
}
