import { S } from './state.js';

export const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const fmt = (x, d = 2) => (x == null || Number.isNaN(x) ? '—' : Number(x).toFixed(d).replace('.', ','));
export const pct0 = x => `${Math.round(x * 100)}%`;
export const plural = (n, a, b, c) => { n = Math.abs(n); const k = n % 10, h = n % 100; return k === 1 && h !== 11 ? a : k >= 2 && k <= 4 && !(h >= 12 && h <= 14) ? b : c; };

/** Кнопка ⓘ; текст підказки береться з глосарія (єдине джерело). */
export const info = id => `<button type="button" class="i" data-glossary="${id}" aria-label="Пояснення: ${esc(S.gmap[id]?.label || id)}"></button>`;

export const GC = { F: '#8B0A0A', D: '#E02020', C: '#E8730C', B: '#3E9B2F', A: '#1F7AE0', 'A+': '#1F7AE0' };
export const GB = { F: '#F6E3E3', D: '#FCE4E4', C: '#FDEBDD', B: '#E5F2E2', A: '#E1EEFC', 'A+': '#E1EEFC' };
export const SEG = ['#8B0A0A', '#E02020', '#E8730C', '#3E9B2F', '#1F7AE0'];
export const SERIES = { M1: '#1F7AE0', M2: '#111827', M3: '#E8730C', M4: '#3E9B2F', M5: '#7C5CE6', M6: '#0E9F9F', M7: '#D6336C', M8: '#6B7280' };

export const badge = (g, size = '', attrs = '') =>
  `<${attrs ? 'button type="button"' : 'span'} class="bd ${size}" style="color:${GC[g]};background:${GB[g]}" ${attrs}>${g}</${attrs ? 'button' : 'span'}>`;

const UP = '<svg width="8" height="8" viewBox="0 0 8 8"><path d="M4 1l3.5 6h-7z"/></svg>';
const DOWN = '<svg width="8" height="8" viewBox="0 0 8 8"><path d="M4 7L.5 1h7z"/></svg>';
/** Чип зміни. good=true — покращення (зелений). */
export function chip(delta, { ref = false, good = delta > 0, text } = {}) {
  if (ref) return `<span class="chip z">Еталон</span>`;
  const r = text ?? String(Math.abs(Math.round(delta)));
  if (Math.abs(delta) < 0.5 && text === undefined) return `<span class="chip z">0</span>`;
  return `<span class="chip ${good ? '' : 'n'}">${delta > 0 ? UP : DOWN}${r}</span>`;
}

const V = [0, 60, 70, 80, 90, 100];
export const scalePos = s => {
  s = Math.max(0, Math.min(100, s)); let i = 0;
  while (i < 4 && s >= V[i + 1]) i++;
  return i * 20 + (s - V[i]) / (V[i + 1] - V[i]) * 20;
};
const bars = () => `<div class="bars">${SEG.map(c => `<i style="background:${c}"></i>`).join('')}</div>`;

/** Шкала оцінок F–A+ із мітками «Еталон» і «Середнє по вибраних». */
export function scaleBig(ref, avg) {
  return `<div class="sc">
    ${['F', 'D', 'C', 'B', 'A', 'A+'].map((g, i) => `<span class="b" style="left:${i * 20}%">${badge(g)}</span>`).join('')}
    ${bars()}
    ${V.map((v, i) => `<span class="l" style="left:${i * 20}%">${v}%</span>`).join('')}
    <div class="mk" style="left:${scalePos(ref)}%"><span>Еталон ${info('ref_marker')}</span></div>
    <div class="mk lo" style="left:${scalePos(avg)}%"><span>Середнє по вибраних ${info('avg_marker')}</span></div>
  </div>`;
}
export const scaleMini = s => `<div class="mini">${bars()}<span class="pt" style="left:${scalePos(s)}%"></span></div>`;

export function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.style.display = 'block';
  clearTimeout(toast._t); toast._t = setTimeout(() => { t.style.display = 'none'; }, 3200);
}

export function setProgress(frac) {
  const p = document.getElementById('progress');
  p.hidden = frac == null; if (frac != null) p.firstElementChild.style.width = `${Math.round(frac * 100)}%`;
}

export const msgsHTML = () => {
  const { errors, warnings } = S.msgs;
  return errors.length || warnings.length
    ? `<div class="msgs">${errors.map(e => `<div class="e">${esc(e.message)}</div>`).join('')}${warnings.map(w => `<div class="w">${esc(w)}</div>`).join('')}</div>` : '';
};

export const download = (name, data, type = 'application/octet-stream') => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data], { type }));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
