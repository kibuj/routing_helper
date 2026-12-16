import { S, invalidate, labelOf } from './state.js';
import { call, runJob } from './api.js';
import { esc, fmt, info, badge, chip, scaleBig, scaleMini, SERIES, plural, setProgress, toast, msgsHTML } from './ui.js';
import { networkSVG } from './network.js';
import { steps } from './step1.js';
import { METRIC_ROWS, cellStat } from './export.js';

const r0 = Math.round;
const name = m => S.gmap[m]?.label || m;
const short = m => name(m).replace(/^M\d\s·\s/, '');
const AXES = [['lambda', 'Рівень навантаження λ'], ['untrusted_share', 'Частка недовірених вузлів, %'], ['penalty', 'Штраф P']];
const SMETRICS = [['score', 'Загальна оцінка'], ['MLU', 'Максимальне завантаження (MLU)'], ['UTN', 'Недовірений транзит (UTN)'], ['UTS', 'Трафік через недовірені вузли (UTS)'],
  ['hops', 'Середня довжина шляху'], ['reach', 'Досяжність'], ['stretch', 'Подовження шляху'], ['delay', 'Середня затримка'], ['util_avg', 'Середнє завантаження']];
const AXDEF = { lambda: [0.2, 1.2], untrusted_share: [0, 40], penalty: [0, 50] };

// ---------- картки ----------
function hero(res) {
  const best = res.ranked[0], d = res.methods[best];
  const ref = best === res.reference;
  const rows = res.ranked.map(m => {
    const x = res.methods[m], ci = x.score.ci;
    return `<div class="mrow"><span class="nm"><b>${m}</b> ${esc(short(m))}</span>
      ${badge(x.grade, '', `data-act="breakdown" data-m="${m}" aria-label="Із чого складається оцінка ${m}"`)}
      <span class="num">${r0(x.score.mean)}%${ci > 0.05 ? ` <span class="ci">±${r0(ci)}</span>` : ''}</span>
      ${chip(x.delta.mean, { ref: m === res.reference })}${scaleMini(x.score.mean)}</div>`;
  }).join('');
  return `<section class="card wide"><h3>Загальна оцінка ${info('score')}</h3>
    <p class="sub">${res.selected.length > 1 ? `Найкращий за вашими пріоритетами — ${esc(name(best))}.` : esc(name(best))} Клацніть по літері, щоб побачити, із чого складається оцінка.</p>
    <div class="hero"><div class="hl">${badge(d.grade, 'lg', `data-act="breakdown" data-m="${best}" aria-label="Із чого складається оцінка"`)}
      <div><div class="bigrow"><span class="big">${r0(d.score.mean)}%</span>${chip(d.delta.mean, { ref })} ${info('delta_chip')}</div>
        <div class="word" style="color:${({ F: '#8B0A0A', D: '#E02020', C: '#E8730C', B: '#3E9B2F' })[d.grade] || '#1F7AE0'}">${d.grade_label} ${info('grade')}</div>
        <div class="sm">${res.selected.length} ${plural(res.selected.length, 'метод', 'методи', 'методів')} порівняно${res.meta.repeats > 1 ? `, повторень: ${res.meta.repeats}` : ''}<br>Недовірених вузлів: ${fmt(res.meta.untrusted_mean, res.meta.repeats > 1 ? 1 : 0)} із ${res.meta.n}</div></div></div>
      ${scaleBig(res.markers.reference, res.markers.average)}</div>
    ${res.selected.length > 1 ? `<div style="margin-top:12px">${rows}</div>` : singleBreakdown(res, best)}</section>`;
}

function singleBreakdown(res, m) {
  const d = res.methods[m];
  return `<div style="margin-top:14px"><h4>З чого складається оцінка</h4>${d.breakdown.map(b => `<div class="mrow" style="grid-template-columns:minmax(150px,1fr) 52px minmax(120px,2fr);${b.weight === 0 ? 'opacity:.45' : ''}">
    <span>${b.label} ${info('crit_' + b.key)}</span><span class="num">${r0(b.value)}</span>${scaleMini(b.value)}</div>`).join('')}</div>`;
}

function exportBtns(which) {
  return `<div class="tools"><button class="link" data-act="exportChart" data-which="${which}" data-f="png">PNG</button><button class="link" data-act="exportChart" data-which="${which}" data-f="svg">SVG</button></div>`;
}
const legend = ms => `<div class="legend2">${ms.map(m => `<span><i style="background:${SERIES[m]}"></i>${m}</span>`).join('')}</div>`;

function sweepCard(res) {
  const c = S.ui.sweepCfg, sw = S.sweep, busy = S.busy2 === 'sweep';
  const hasCI = sw && Object.values(sw.series).some(s => s.ci.some(v => v > 1e-9));
  return `<section class="card"><div class="card-h"><div><h3>Залежність від параметра</h3><p class="sub">Як змінюється показник, коли змінюється умова.</p></div>${sw ? exportBtns('line') : ''}</div>
    <div class="fr"><div class="f"><div class="fl">Вісь X ${info('sweep_axis')}</div><select data-ui="sweepCfg.axis" data-act-change="sweepAxis">${AXES.map(([k, t]) => `<option value="${k}" ${c.axis === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
      <div class="f"><div class="fl">Вісь Y ${info('sweep_metric')}</div><select data-ui="sweepCfg.metric">${SMETRICS.map(([k, t]) => `<option value="${k}" ${c.metric === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div></div>
    <div class="fl">Діапазон і точки ${info('sweep_range')}</div>
    <div class="row-btns" style="align-items:center"><input type="number" step="any" value="${c.start}" data-ui="sweepCfg.start" style="width:90px"> <span class="sm">до</span>
      <input type="number" step="any" value="${c.stop}" data-ui="sweepCfg.stop" style="width:90px"> <span class="sm">точок</span>
      <input type="number" min="2" max="30" value="${c.points}" data-ui="sweepCfg.points" style="width:70px"><button class="btn s sm2" data-act="buildSweep" ${busy ? 'disabled' : ''}>${busy ? 'Розрахунок…' : 'Побудувати'}</button></div>
    ${S.ui.sweepError ? `<div class="err">${esc(S.ui.sweepError)}</div>` : ''}
    ${sw ? `${legend(Object.keys(sw.series))}<div id="chart-line" class="chart" role="img" aria-label="Графік залежності"></div>
      ${hasCI ? `<p class="sm">Світла смуга — довірчий інтервал 95% ${info('ci_band')}. Якщо смуги методів перекриваються, різниця може бути випадковою.</p>` : ''}`
      : `<p class="sm" style="margin-top:16px">${busy ? 'Розрахунок графіка…' : 'Натисніть «Побудувати».'}</p>`}</section>`;
}

const radarCard = res => `<section class="card"><div class="card-h"><div><h3>Профіль методів</h3><p class="sub">Оцінки за критеріями, 0–100%.</p></div>${exportBtns('radar')}</div>
  ${legend(res.selected)}<div id="chart-radar" class="chart rad" role="img" aria-label="Радарна діаграма критеріїв"></div></section>`;

export function insightsHTML(res) {
  const by = k => res.insights.filter(i => i.kind === k).map(i => `<p>${esc(i.text)}</p>`).join('');
  const warn = by('warning'), app = by('applicability');
  return by('recommendation') + by('comparison') + by('best') + (warn ? `<h4>Попередження</h4>${warn}` : '') +
    (app ? `<details><summary>Коли який метод доречний</summary>${app}</details>` : '');
}

const fmtVal = (row, v) => (row[3] === 'p' ? String(r0(v * 100)) : row[0] === 'score' || row[0].startsWith('crit:') ? String(r0(v)) : fmt(v, row[3]));
function deltaSmall(row, s, refS, isRef) {
  if (isRef || !refS) return '';
  const dir = row[4], key = row[0];
  let diff, txt;
  if (row[3] === 'p') { diff = (s.mean - refS.mean) * 100; txt = `${diff > 0 ? '+' : '−'}${Math.abs(r0(diff))} п.п.`; }
  else if (key === 'score' || key.startsWith('crit:')) { diff = s.mean - refS.mean; txt = `${diff > 0 ? '+' : '−'}${Math.abs(r0(diff))}`; }
  else { if (Math.abs(refS.mean) < 1e-9) return ''; diff = (s.mean / refS.mean - 1) * 100; txt = `${diff > 0 ? '+' : '−'}${Math.abs(r0(diff))}%`; }
  if (Math.abs(diff) < 0.5) return '';
  return `<small class="${dir * diff > 0 ? 'g' : 'r'}">${txt}</small>`;
}

export function tableHTML(res) {
  let out = `<table><tr><th></th>${res.selected.map(m => `<th>${m}${m === res.reference ? ' · еталон' : ''}</th>`).join('')}</tr>`;
  let pendingGroup = null;
  for (const row of METRIC_ROWS) {
    if (row[1] === null) { pendingGroup = row[0]; continue; }
    const stats = res.selected.map(m => cellStat(res, m, row[0]));
    if (stats.some(s => !s)) continue;
    if (pendingGroup) { out += `<tr class="grp"><td colspan="${res.selected.length + 1}">${pendingGroup}</td></tr>`; pendingGroup = null; }
    const vals = stats.map(s => s.mean), best = row[4] > 0 ? Math.max(...vals) : Math.min(...vals), spread = Math.max(...vals) - Math.min(...vals);
    const refS = cellStat(res, res.reference, row[0]);
    out += `<tr><td>${row[1]} ${info(row[2])}</td>${stats.map((s, i) => {
      const m = res.selected[i], k = row[3] === 'p' ? 100 : 1;
      return `<td class="${spread > 1e-9 && Math.abs(s.mean - best) < 1e-9 ? 'best' : ''}">${fmtVal(row, s.mean)}${s.ci * k > 0.005 ? ` <span class="ci">±${fmtVal(row, s.ci)}</span>` : ''}${deltaSmall(row, s, refS, m === res.reference)}</td>`;
    }).join('')}</tr>`;
  }
  return out + '</table>';
}

function tableCard(res) {
  return `<section class="card wide"><div class="card-h"><div><h3>Порівняльна таблиця</h3>
    <p class="sub">Найкраще значення виділено. Зелена й червона позначки — зміна відносно еталона ${info('delta_chip')}. Завантаження каналу ρ ${info('rho')} — частка використаної пропускної здатності.</p></div>
    <div class="tools"><button class="link" data-act="exportCSV">CSV</button></div></div><div class="ov">${tableHTML(res)}</div></section>`;
}

function pathsTable(d) {
  const ref = d.ref_paths ? new Map(d.ref_paths.map(p => [p.dst, p])) : null;
  const cell = p => (p ? (p.path ? esc(p.path.join(' → ')) : 'кілька рівнозначних шляхів') + (p.hops != null ? ` <span class="ci">(${fmt(p.hops, p.path ? 0 : 2)})</span>` : '') : '—');
  return `<details open><summary>Шляхи від кореня текстом</summary><div class="scroll"><table><tr><th>Призначення</th><th>${esc(d.method)}: шлях (хопів)</th>${ref ? `<th>${esc(d.reference)}: шлях (хопів)</th>` : ''}</tr>
    ${d.paths.map(p => `<tr><td>${esc(p.dst)}</td><td style="text-align:left">${p.path || p.hops != null ? cell(p) : '<span class="err">недосяжно</span>'}</td>${ref ? `<td style="text-align:left">${cell(ref.get(p.dst))}</td>` : ''}</tr>`).join('')}</table></div></details>`;
}

function routesCard(res) {
  const u = S.ui, R = S.routes;
  const method = u.routesMethod && res.selected.includes(u.routesMethod) ? u.routesMethod : res.ranked[0];
  const ids = S.scn.network.nodes;
  const root = u.routesRoot ?? ids[0]?.id;
  let svg = '<p class="sm">Розрахунок…</p>';
  if (R?.data) {
    const st = R.data.edges;
    svg = networkSVG(S.scn.network, { untrusted: new Set(R.data.untrusted), mark: new Set([R.data.root]), edgeStyle: i => {
      const e = st[i];
      const color = { trusted: '#3E9B2F', after_untrusted: '#E02020', unused: '#D4D9E1' }[e.status];
      if (e.change === 'removed') return { color: '#9CA3AF', width: 2.5, dash: '2 5' };
      return { color, width: e.status === 'unused' ? 1.2 : 2 + Math.min(6, e.rho * 5), dash: e.change === 'added' ? '7 4' : null, opacity: e.status === 'unused' ? 0.8 : 1 };
    } });
  }
  return `<section class="card wide"><h3>Маршрути від вузла</h3>
    <p class="sub">Куди йде трафік від вибраного вузла за обраним методом.</p>
    <div class="fr" style="max-width:640px"><div class="f"><div class="fl">Метод ${info(method)}</div><select data-ui="routesMethod" data-act-change="loadRoutes">${res.selected.map(m => `<option value="${m}" ${m === method ? 'selected' : ''}>${esc(name(m))}</option>`).join('')}</select></div>
      <div class="f"><div class="fl">Корінь (вузол) ${info('node')}</div><select data-ui="routesRoot" data-type="int" data-act-change="loadRoutes">${ids.map(n => `<option value="${n.id}" ${n.id === root ? 'selected' : ''}>${esc(n.label)}</option>`).join('')}</select></div></div>
    ${method !== res.reference ? `<label class="ck"><input type="checkbox" ${u.routesCompare ? 'checked' : ''} data-ui="routesCompare" data-act-change="loadRoutes"> Показати різницю з еталоном ${res.reference}</label>` : ''}
    ${svg}
    ${R?.data ? pathsTable(R.data) : ''}
    <div class="legend"><span><i class="ln" style="border-color:#3E9B2F"></i>Через довірені вузли</span><span><i class="ln" style="border-color:#E02020"></i>Після недовіреного вузла</span>
      <span><i class="ln" style="border-color:#D4D9E1"></i>Не використовується</span>${info('edge_legend')}
      ${u.routesCompare && method !== res.reference ? '<span>Пунктир кольором — новий шлях, сірий пунктир — шлях, якого вже немає</span>' : ''}</div></section>`;
}

function whatifCard(res) {
  const sel = new Set(S.ui.whatifNodes), W = S.whatif;
  const det = W ? res.selected.map(m => {
    const x = W.methods[m];
    return `<div class="gl"><b>${m}</b> ${x.trust_aware ? '' : '<span class="sm">(не враховує довіру — таблиці не змінюються)</span>'}
      <p>Змінилось записів таблиць ${info('route_changes')}: <b>${x.changed}</b> із ${x.total} (${r0(x.changed_share * 100)}%). Недовірений транзит: ${fmt(x.before.UTN)} → ${fmt(x.after.UTN)}; середня довжина: ${fmt(x.before.hops)} → ${fmt(x.after.hops)}; досяжність: ${r0(x.before.reach * 100)}% → ${r0(x.after.reach * 100)}%.</p>
      ${x.top_changes.length ? `<details><summary>Найбільші зміни шляхів (${x.top_changes.length})</summary>${x.top_changes.map(c => `<div class="pathl"><b>${esc(c.src_label)} → ${esc(c.dst_label)}</b>: ${c.old ? esc(c.old.join(' – ')) : 'наступні вузли ' + esc(c.old_next.join(', ') || '—')} ⟶ ${c.new ? esc(c.new.join(' – ')) : c.new_next.length ? 'наступні вузли ' + esc(c.new_next.join(', ')) : 'недосяжно'}</div>`).join('')}</details>` : ''}</div>`;
  }).join('') : '';
  return `<section class="card wide"><h3>Що, якщо вузли втратять довіру ${info('whatif_nodes')}</h3>
    <p class="sub">Позначте вузли, які раптово стають недовіреними. Програма покаже, скільки записів у таблицях маршрутизації зміниться, і додасть до оцінки критерій «Стабільність».</p>
    <div class="grid split"><div>
      <div class="row-btns" style="align-items:end"><div class="f" style="margin:0"><div class="fl">Клік по вузлу ${info('whatif_nodes')}</div><select data-ui="whatifTool" data-render>
        <option value="one" ${S.ui.whatifTool !== 'zone' ? 'selected' : ''}>Один вузол</option><option value="zone" ${S.ui.whatifTool === 'zone' ? 'selected' : ''}>Зона навколо вузла</option></select></div>
        ${S.ui.whatifTool === 'zone' ? `<div class="f" style="margin:0"><div class="fl">Радіус, хопів ${info('zone_radius')}</div><input type="number" min="0" max="5" value="${S.ui.zone}" data-ui="zone" style="width:80px"></div>` : ''}</div>
      ${networkSVG(S.scn.network, { untrusted: new Set(res.meta.repeats === 1 ? S.scn.trust.untrusted : []), mark: sel, click: true })}
      <div class="row-btns" style="margin-top:12px"><button class="btn sm2" data-act="whatifApply" ${sel.size ? '' : 'disabled'}>Застосувати (${sel.size})</button>
      <button class="btn s sm2" data-act="whatifReset" ${S.scn.whatif || sel.size ? '' : 'disabled'}>Скинути</button></div></div>
      <div>${det || '<p class="sm">Клацніть по вузлах, потім «Застосувати».</p>'}</div></div></section>`;
}

export function view() {
  const res = S.result;
  if (!res) return `${steps(4)}<section class="card"><h3>Результатів ще немає</h3><p class="sub">Заповніть кроки 1–3 і натисніть «Розрахувати».</p><button class="btn" data-act="go" data-step="3">До кроку 3</button></section>`;
  return `${steps(4)}${msgsHTML()}<div class="grid">${hero(res)}${sweepCard(res)}${radarCard(res)}
    <section class="card wide ins"><h3>Висновки</h3><p class="sub">Складено за правилами з ваших даних, без довільних оцінок.</p>${insightsHTML(res)}</section>
    ${tableCard(res)}${routesCard(res)}${whatifCard(res)}</div>
    <div class="bar"><button class="btn s" data-act="go" data-step="3">Змінити параметри</button>
      <div class="row-btns" style="align-items:center"><input type="text" value="${esc(S.scn.name)}" data-bind="scn.name" data-keep style="width:220px" aria-label="Назва аналізу">
        <button class="btn" data-act="saveHistory">Зберегти в історію</button>
        <button class="btn s" data-act="exportJSON">JSON сценарію</button><button class="btn s" data-act="exportReport">HTML-звіт</button></div></div>`;
}

export function breakdownHTML(m) {
  const d = S.result.methods[m];
  const rows = d.breakdown.map(b => `<tr style="${b.weight === 0 ? 'opacity:.45' : ''}"><td>${b.label} ${info('crit_' + b.key)}</td><td>${r0(b.value)}</td><td>${b.weight}</td><td>${fmt(b.contribution, 1)}</td></tr>`).join('');
  return `<div class="card-h"><h3>${m}: ${r0(d.score.mean)}% ${badge(d.grade)}</h3><button class="x" data-act="closeDlg" aria-label="Закрити">×</button></div>
    <p class="sub">${esc(name(m))}. Оцінка — зважене середнє критеріїв; нульова вага вимикає критерій.</p>
    <table><tr><th>Критерій</th><th>Значення</th><th>Вага</th><th>Внесок</th></tr>${rows}</table>
    <p class="sm" style="margin-top:12px">Безпека = 100 × (1 − UTS); довжина = 100 × min(1, H<sub>M1</sub>/H); завантаження = 100 × (1 − min(1, MLU)); досяжність = 100 × R.</p>`;
}

// ---------- дії ----------
export async function buildSweep(r) {
  const c = S.ui.sweepCfg;
  S.busy2 = 'sweep'; S.ui.sweepError = null; r();
  try {
    S.sweep = await runJob('/api/sweep', { scenario: S.scn, axis: c.axis, metric: c.metric, start: +c.start, stop: +c.stop, points: +c.points });
  } catch (e) { S.ui.sweepError = e.message; S.sweep = null; }
  S.busy2 = null; r();
}

export async function loadRoutes(r) {
  const res = S.result; if (!res) return;
  const u = S.ui, method = u.routesMethod && res.selected.includes(u.routesMethod) ? u.routesMethod : res.ranked[0];
  const root = u.routesRoot ?? S.scn.network.nodes[0].id;
  S.routes = { data: null }; r();
  try { S.routes.data = await call('/api/routes', { body: { scenario: S.scn, method, root, compare: u.routesCompare && method !== res.reference } }); }
  catch (e) { toast(e.message); }
  r();
}

export async function runAnalysis(r, keepScroll = false) {
  S.msgs = { errors: [], warnings: [] };
  try {
    const v = await call('/api/scenario/validate', { body: S.scn });
    if (!v.ok) { S.msgs.errors = v.errors; r(); scrollTo(0, 0); return; }
    S.msgs.warnings = v.warnings;
  } catch (e) { S.msgs.errors = e.errors; r(); return; }
  S.busy = { text: 'Розрахунок' }; r(); setProgress(0.04);
  try {
    S.result = await runJob('/api/analyze', { scenario: S.scn }, (d, t) => setProgress(Math.max(0.04, d / t)));
    S.sweep = null; S.routes = null; S.whatif = null;
    S.ui.step = 4; S.ui.routesMethod = S.result.ranked[0]; S.ui.routesRoot = null;
    if (S.scn.whatif) S.whatif = await call('/api/whatif', { body: { scenario: S.scn, nodes: S.scn.whatif.untrusted } });
  } catch (e) { S.msgs.errors = e.errors || [{ message: e.message }]; S.result = null; }
  S.busy = null; setProgress(null); r(); if (!keepScroll) scrollTo(0, 0);
  if (S.result) { buildSweep(r); loadRoutes(r); }
}

export async function whatifToggle(id) {
  const s = new Set(S.ui.whatifNodes);
  if (S.ui.whatifTool === 'zone') {
    const net = { nodes: S.scn.network.nodes, edges: S.scn.network.edges };
    const z = await call('/api/trust/tool', { body: { network: net, tool: 'zone', center: id, radius: S.ui.zone } });
    z.untrusted.forEach(x => s.add(x));
  } else s.has(id) ? s.delete(id) : s.add(id);
  S.ui.whatifNodes = [...s];
}

export const actions = {
  breakdown: el => { const d = document.getElementById('dlg'); d.innerHTML = breakdownHTML(el.dataset.m); d.showModal(); },
  closeDlg: () => document.getElementById('dlg').close(),
  buildSweep: (_, r) => buildSweep(r),
  sweepAxis: (_, r) => { const c = S.ui.sweepCfg; [c.start, c.stop] = AXDEF[c.axis]; r(); },
  loadRoutes: (_, r) => loadRoutes(r),
  whatifApply: async (_, r) => { S.scn.whatif = { untrusted: [...S.ui.whatifNodes] }; await runAnalysis(r, true); },
  whatifReset: async (_, r) => { S.scn.whatif = null; S.whatif = null; S.ui.whatifNodes = []; await runAnalysis(r, true); },
  saveHistory: async () => {
    await call('/api/history', { body: { name: S.scn.name || 'Без назви', scenario: S.scn, result: S.result } });
    toast('Збережено в історії');
  },
};
export { invalidate, labelOf };
