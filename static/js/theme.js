// Apparence : thèmes, fonds d'écran, verre dépoli, densité.
import { withT } from './core.js';

export const THEMES = [
  { id: 'aurore', name: 'Aurore', c: ['#0b0a18', '#8b5cf6', '#ec4899'] },
  { id: 'ocean', name: 'Océan', c: ['#05111d', '#0ea5e9', '#2dd4bf'] },
  { id: 'emeraude', name: 'Émeraude', c: ['#05130e', '#10b981', '#a3e635'] },
  { id: 'crepuscule', name: 'Crépuscule', c: ['#150a0c', '#f97316', '#f43f5e'] },
  { id: 'neon', name: 'Néon', c: ['#05040c', '#22d3ee', '#e879f9'] },
  { id: 'graphite', name: 'Graphite', c: ['#0e1014', '#a3b1c6', '#f8fafc'] },
  { id: 'clair', name: 'Clair', c: ['#eef1f8', '#6d28d9', '#db2777'] },
  { id: 'sable', name: 'Sable', c: ['#f3ede3', '#c2410c', '#be123c'] },
];
export const BACKGROUNDS = [
  { id: 'none', name: 'Uni' }, { id: 'aurora', name: 'Aurore boréale' }, { id: 'nebula', name: 'Nébuleuse' },
  { id: 'waves', name: 'Vagues' }, { id: 'grid', name: 'Grille néon' }, { id: 'bokeh', name: 'Bokeh' }, { id: 'mesh', name: 'Dégradé maillé' },
];
export const ACCENTS = ['', '#8b5cf6', '#6366f1', '#0ea5e9', '#14b8a6', '#10b981', '#84cc16', '#f59e0b', '#f97316', '#ef4444', '#ec4899', '#d946ef'];

function hexToRgb(h) {
  const m = /^#?([0-9a-f]{6})$/i.exec(h || ''); if (!m) return null;
  const n = parseInt(m[1], 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255].join(',');
}

export function applyAppearance(a = {}, mode) {
  const r = document.documentElement, s = r.style;
  r.dataset.theme = a.theme || 'aurore';
  if (mode) r.dataset.mode = mode;
  s.setProperty('--panel-a', ((a.panel_opacity ?? 72) / 100).toFixed(2));
  s.setProperty('--glass', (a.glass_blur ?? 18) + 'px');
  s.setProperty('--bg-dim', ((a.bg_dim ?? 35) / 100).toFixed(2));
  s.setProperty('--bg-blur', (a.bg_blur ?? 0) + 'px');
  s.setProperty('--radius', (a.radius ?? 14) + 'px');
  s.setProperty('--fs', ((a.font_scale ?? 100) / 100).toFixed(2));
  const compact = a.density === 'compact';
  s.setProperty('--pad', compact ? '16px' : '22px');
  s.setProperty('--gap', compact ? '12px' : '18px');
  const rgb = hexToRgb(a.accent);
  if (rgb) { s.setProperty('--accent', a.accent); s.setProperty('--accent-rgb', rgb); }
  else { s.removeProperty('--accent'); s.removeProperty('--accent-rgb'); }
  r.dataset.anim = a.animations === false ? 'off' : 'on';
  r.classList.toggle('sb-compact', !!a.sidebar_compact);
  const bg = document.getElementById('bgLayer');
  bg.className = 'bg-layer';
  bg.style.backgroundImage = '';
  if (a.background === 'custom' && a.background_image) {
    bg.style.backgroundImage = `url("${withT('/api/appearance/bg/' + encodeURIComponent(a.background_image))}")`;
  } else {
    bg.classList.add('bg-' + (a.background || 'aurora'));
  }
}
