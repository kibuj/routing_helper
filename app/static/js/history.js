import { S, defaultScenario } from './state.js';
import { call } from './api.js';
import { esc, badge, toast, fmt } from './ui.js';
import { scoring } from './history_grade.js';

const date = iso => new Date(iso).toLocaleString('uk-UA', { dateStyle: 'medium', timeStyle: 'short' });

export async function loadHistory() { S.history = await call('/api/history'); }

function compareHTML() {
  const c = S.ui.compare;
  if (!c) return '';
  const [a, b] = c;
  const ms = [...new Set([...a.result.selected, ...b.result.selected])];
  const sc = (r, m) => r.methods[m]?.score.mean;
  return `<section class="card wide"><h3>Порівняння: «${esc(a.name)}» і «${esc(b.name)}»</h3><p class="sub">Загальна оцінка методів у двох збережених аналізах.</p>
    <div class="ov"><table><tr><th>Метод</th><th>${esc(a.name)}</th><th>${esc(b.name)}</th><th>Різниця</th></tr>${ms.map(m => {
      const x = sc(a.result, m), y = sc(b.result, m), d = x != null && y != null ? y - x : null;
      return `<tr><td><b>${m}</b></td><td>${x != null ? `${Math.round(x)} ${badge(scoring(x))}` : '—'}</td><td>${y != null ? `${Math.round(y)} ${badge(scoring(y))}` : '—'}</td>
        <td>${d == null ? '—' : `<small class="${d >= 0 ? 'g' : 'r'}">${d > 0 ? '+' : d < 0 ? '−' : ''}${Math.abs(Math.round(d))}</small>`}</td></tr>`;
    }).join('')}</table></div></section>`;
}

export function view() {
  const h = S.history, sel = new Set(S.ui.histSel);
  const rows = h.map(x => `<tr><td><input type="checkbox" data-hsel="${x.id}" ${sel.has(x.id) ? 'checked' : ''} aria-label="Вибрати для порівняння"></td>
    <td><input type="text" value="${esc(x.name)}" data-hname="${x.id}" style="min-width:180px"></td><td>${date(x.created_at)}</td><td>${x.methods.join(', ')}</td>
    <td>${x.best ? `<b>${x.best}</b> ${Math.round(x.best_score)} ${badge(scoring(x.best_score))}` : '—'}</td>
    <td><button class="btn s sm2" data-act="histOpen" data-id="${x.id}">Відкрити</button> <button class="btn s sm2" data-act="histDup" data-id="${x.id}">Дублювати</button> <button class="x" data-act="histDel" data-id="${x.id}" aria-label="Видалити">×</button></td></tr>`).join('');
  return `<div class="grid"><section class="card wide"><div class="card-h"><div><h3>Історія аналізів</h3><p class="sub">Збережені аналізи зберігаються на сервері. Позначте два, щоб порівняти.</p></div>
    <button class="btn s sm2" data-act="histCompare" ${sel.size === 2 ? '' : 'disabled'}>Порівняти вибрані</button></div>
    ${h.length ? `<div class="ov hist"><table><tr><th></th><th>Назва</th><th>Дата</th><th>Методи</th><th>Найкращий</th><th></th></tr>${rows}</table></div>` : '<p class="sm">Поки що порожньо. Збережіть аналіз на сторінці результатів.</p>'}</section>${compareHTML()}</div>`;
}

export const actions = {
  histOpen: async (el, r) => {
    const x = await call('/api/history/' + el.dataset.id);
    S.scn = { ...defaultScenario(), ...x.scenario }; S.result = x.result; S.sweep = S.whatif = S.routes = null;
    S.ui.view = 'new'; S.ui.step = 4; S.ui.routesMethod = x.result.ranked[0]; S.ui.routesRoot = null; S.msgs = { errors: [], warnings: [] };
    r(true);
  },
  histDup: async (_, r) => { await call(`/api/history/${_.dataset.id}/duplicate`, { method: 'POST' }); await loadHistory(); toast('Копію створено'); r(); },
  histDel: async (el, r) => { await call('/api/history/' + el.dataset.id, { method: 'DELETE' }); S.ui.histSel = S.ui.histSel.filter(i => i !== +el.dataset.id); await loadHistory(); r(); },
  histCompare: async (_, r) => { S.ui.compare = await Promise.all(S.ui.histSel.map(i => call('/api/history/' + i))); r(); },
};
export async function rename(id, name) { await call('/api/history/' + id, { method: 'PATCH', body: { name } }); toast('Назву змінено'); }
export function toggleSel(id, on) {
  const s = new Set(S.ui.histSel); on ? s.add(id) : s.delete(id);
  S.ui.histSel = [...s].slice(-2); S.ui.compare = null;
}
export { fmt };
