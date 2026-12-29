// « À la sortie » : mise en mots du fichier final, avant (prévision) et après (fichier contrôlé).
import { icon, esc, fmtSize } from './core.js';

export const V = { h264: 'H.264', h265: 'H.265', vp9: 'VP9', vp8: 'VP8', av1: 'AV1', mpeg4: 'MPEG-4', wmv: 'WMV', '?': 'codec du site' };
export const A = { aac: 'AAC', opus: 'Opus', mp3: 'MP3', flac: 'FLAC', vorbis: 'Vorbis', ac3: 'AC-3', eac3: 'E-AC-3', pcm: 'WAV', alac: 'ALAC', wma: 'WMA', '?': 'codec du site' };
export const COMPAT = { all: ['ok', 'Lisible partout'], recent: ['accent', 'Appareils récents'], vlc: ['warn', 'Lecteur VLC conseillé'], check: ['', 'Vérifié à la réception'] };
export const vname = (c) => V[c] || c, aname = (c) => A[c] || c;
export const sizeTxt = (size, exact) => size ? (exact ? '' : '≈ ') + fmtSize(size) : 'poids inconnu';

// « MP3 · 320 kb/s » plutôt que « MP3 · MP3 320 kb/s »
const aud = (x, rate, box) => [aname(x.acodec) === box ? '' : aname(x.acodec), rate && x.a_kbps ? `${x.a_kbps} kb/s` : ''].filter(Boolean).join(' ');

export function planLabel(p) {
  const bits = [String(p.container || '').toUpperCase()];
  if (p.vcodec !== 'none') bits.push(p.label, vname(p.vcodec));
  if (p.acodec !== 'none') bits.push(aud(p, p.vcodec === 'none', bits[0]));
  return bits.filter(Boolean).join(' · ') + (p.size ? ' · ' + sizeTxt(p.size, p.exact) : '');
}

export function resultLine(r, d) {
  const bits = [String(r.container || '').toUpperCase()];
  if (r.w && r.vcodec !== 'none') bits.push(`${r.w}×${r.h}`, vname(r.vcodec));
  if (r.acodec !== 'none') bits.push(aud(r, true, bits[0])); else if (r.vcodec !== 'none') bits.push('sans son');
  const [cls, txt] = COMPAT[r.compat] || ['', ''];
  return `<span class="tag ok" title="Fichier mesuré après téléchargement">${icon('check', 12)} ${esc(bits.join(' · '))}</span>${txt && r.compat !== 'all' ? `<span class="tag ${cls}">${esc(txt)}</span>` : ''}`;
}
