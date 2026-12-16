import { S } from './state.js';
import { esc } from './ui.js';

export function list() {
  const q = (S.ui.q || '').trim().toLowerCase();
  const items = S.glossary.filter(g => !q || `${g.label} ${g.symbol} ${g.hint}`.toLowerCase().includes(q));
  const groups = [...new Set(items.map(g => g.group))];
  return groups.map(gr => `<h4>${esc(gr)}</h4>${items.filter(g => g.group === gr).map(g => `<div class="gl" id="g-${g.id}">
    <b>${esc(g.label)}</b>${g.symbol ? ` <span class="sm">· ${esc(g.symbol)}</span>` : ''}<p>${esc(g.hint)}</p>
    ${g.formula ? `<p class="sm">Формула: ${esc(g.formula)}</p>` : ''}${g.range_default ? `<p class="sm">${esc(g.range_default)}</p>` : ''}</div>`).join('')}`).join('') || '<p class="sm">Нічого не знайдено.</p>';
}

export const view = () => `<div class="grid"><section class="card wide"><h3>Довідник</h3><p class="sub">Що означає кожне поле, метод і показник. ${S.glossary.length} записів.</p>
  <input type="text" placeholder="Пошук за назвою чи позначенням" value="${esc(S.ui.q || '')}" data-search style="max-width:380px"><div id="gl-list">${list()}</div></section></div>`;
