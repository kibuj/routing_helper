import { S, METHOD_IDS, hasRandom, invalidate } from './state.js';
import { esc, info, msgsHTML } from './ui.js';
import { steps } from './step1.js';

const WEIGHTS = [['trust', 'Безпека', 'weight_trust'], ['length', 'Довжина шляхів', 'weight_length'], ['load', 'Завантаження каналів', 'weight_load'],
  ['reach', 'Досяжність', 'weight_reach'], ['stability', 'Стабільність при зміні довіри', 'weight_stability']];

const first = (s, min = 38) => { const p = s.split(/(?<=[.!?])\s+/); return (p[0].length < min && p[1] ? p[0] + ' ' + p[1] : p[0]); };

function methodCards() {
  return METHOD_IDS.map(m => {
    const g = S.gmap[m] || { label: m, hint: '' };
    return `<label class="mc"><input type="checkbox" ${S.scn.methods.includes(m) ? 'checked' : ''} data-method="${m}">
      <span style="flex:1;padding-right:26px"><b>${esc(g.label)}</b><span class="sm">${esc(first(g.hint))}</span></span>${info(m)}</label>`;
  }).join('');
}

export function view() {
  const sc = S.scn, p = sc.params, w = sc.weights;
  return `${steps(3)}${msgsHTML()}
  <div class="grid split">
    <section class="card"><h3>Методи</h3><p class="sub">Оберіть один або кілька методів. Якщо метод один, програма покаже його сильні та слабкі сторони.</p>
      ${methodCards()}
      <details><summary>Додаткові параметри</summary>
        <div class="fr"><div class="f"><div class="fl">Штраф P (M7) ${info('penalty_P')}</div><input type="number" min="0" max="100" value="${p.penalty}" data-bind="scn.params.penalty"></div>
          <div class="f"><div class="fl">Чутливість β (M5) ${info('beta')}</div><input type="number" min="0" max="10" step="0.5" value="${p.beta}" data-bind="scn.params.beta"></div></div>
        <div class="f"><div class="fl">C_ref (M3) ${info('cref')}</div><input type="number" min="0.1" step="any" placeholder="за замовчуванням — найбільша ємність" value="${p.cref ?? ''}" data-bind="scn.params.cref" data-type="nullnum"></div>
      </details>
      <div class="f"><div class="fl">Порівнювати з… ${info('reference_method')}</div>
        <select data-bind="scn.reference">${METHOD_IDS.map(m => `<option value="${m}" ${sc.reference === m ? 'selected' : ''}>${esc(S.gmap[m]?.label || m)}</option>`).join('')}</select></div>
    </section>
    <div class="stack">
      <section class="card"><h3>Що для вас важливіше</h3><p class="sub">Вага від 0 до 5. Нуль вимикає критерій.</p>
        ${WEIGHTS.map(([k, t, g]) => {
          const off = k === 'stability' && !sc.whatif;
          return `<div class="f"><div class="fl">${t}: <b data-out="scn.weights.${k}">${off ? '—' : w[k]}</b> ${info(g)}</div>
            <input type="range" min="0" max="5" value="${w[k]}" data-bind="scn.weights.${k}" data-live ${off ? 'disabled' : ''}></div>`;
        }).join('')}
        <p class="sm">«Стабільність» вмикається після аналізу в режимі «Що, якщо» на сторінці результатів.</p>
      </section>
      ${hasRandom() ? `<section class="card"><h3>Повторення</h3><p class="sub">У сценарії є випадкова довіра, тому розрахунок можна повторити.</p>
        <div class="f"><div class="fl">Повторень ${info('repeats')}</div><input type="number" min="1" max="100" value="${sc.repeats}" data-bind="scn.repeats" data-type="int"></div>
        ${sc.network.generator ? `<label class="ck"><input type="checkbox" ${sc.vary_network ? 'checked' : ''} data-bind="scn.vary_network"> Нова мережа для кожного повтору</label>` : ''}</section>` : ''}
    </div>
  </div>
  <div class="bar"><button class="btn s" data-act="go" data-step="2">Назад</button><button class="btn" data-act="run" ${S.busy ? 'disabled' : ''}>Розрахувати</button></div>`;
}

export function toggleMethod(m, on) {
  const s = new Set(S.scn.methods);
  on ? s.add(m) : s.delete(m);
  S.scn.methods = METHOD_IDS.filter(x => s.has(x));
  invalidate();
}
