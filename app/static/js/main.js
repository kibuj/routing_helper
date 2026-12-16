import { S, load, save, readHash, writeHash, setNetwork, setPath, invalidate } from './state.js';
import { call } from './api.js';
import { esc, toast } from './ui.js';
import { disposeCharts, mountResults } from './charts.js';
import * as step1 from './step1.js';
import * as step2 from './step2.js';
import * as step3 from './step3.js';
const _t = step3.toggleMethod;
import * as results from './results.js';
import * as hist from './history.js';
import * as gloss from './glossary.js';
import * as exp from './export.js';

const app = document.getElementById('app');
const pop = document.getElementById('pop');

// ---------- відображення ----------
export function render() {
  disposeCharts();
  const v = S.ui.view;
  app.innerHTML = v === 'history' ? hist.view() : v === 'glossary' ? gloss.view()
    : [step1.view, step2.view, step3.view, results.view][S.ui.step - 1]();
  app.classList.toggle('busy', !!S.busy);
  document.getElementById('nav').innerHTML = [['new', 'Новий аналіз'], ['history', 'Історія'], ['glossary', 'Довідник']]
    .map(([k, t]) => `<button data-act="nav" data-v="${k}" class="${v === k ? 'on' : ''}">${t}</button>`).join('');
  if (v === 'new' && S.ui.step === 4) mountResults();
  save(); writeHash();
}

// ---------- підказки з глосарія ----------
function showTip(b) {
  const g = S.gmap[b.dataset.glossary];
  if (!g) return;
  clearTimeout(hideTimer);
  pop.innerHTML = `<b>${esc(g.label)}${g.symbol ? ' · ' + esc(g.symbol) : ''}</b><p>${esc(g.hint)}</p>${g.formula ? `<p class="m">Формула: ${esc(g.formula)}</p>` : ''}${g.range_default ? `<p class="m">${esc(g.range_default)}</p>` : ''}<p><button class="link" data-act="nav" data-v="glossary" data-anchor="${esc(g.id)}">Усі пояснення</button></p>`;
  pop.style.display = 'block';
  const r = b.getBoundingClientRect();
  pop.style.left = Math.max(8, Math.min(scrollX + r.left - 8, scrollX + innerWidth - pop.offsetWidth - 8)) + 'px';
  // над значком, щоб не закривати саме поле; якщо місця нема — під ним
  const above = scrollY + r.top - pop.offsetHeight - 8;
  pop.style.top = (above > scrollY + 8 ? above : scrollY + r.bottom + 8) + 'px';
}
let hideTimer;
const hideNow = () => { clearTimeout(hideTimer); pop.style.display = 'none'; };
const hideTip = () => { clearTimeout(hideTimer); hideTimer = setTimeout(hideNow, 180); };  // пауза, щоб устигнути навести на «Усі пояснення»
pop.addEventListener('mouseenter', () => clearTimeout(hideTimer));
pop.addEventListener('mouseleave', hideTip);

// ---------- значення полів ----------
function coerce(el) {
  const t = el.dataset.type;
  if (el.type === 'checkbox') return el.checked;
  if (t === 'int') return parseInt(el.value, 10);
  if (t === 'nullnum') return el.value === '' ? null : Number(el.value);
  if (el.type === 'number' || el.type === 'range') return el.value === '' ? 0 : Number(el.value);
  return el.value;
}

function applyValue(el) {
  const path = el.dataset.bind ? el.dataset.bind : el.dataset.ui ? 'ui.' + el.dataset.ui : null;
  if (!path) return false;
  const v = coerce(el);
  setPath(path, v);
  if (el.dataset.bind && !el.hasAttribute('data-keep')) invalidate();
  if (path === 'scn.traffic.model' && v === 'hotspot' && S.scn.traffic.hotspot == null) S.scn.traffic.hotspot = S.scn.network.nodes[0]?.id ?? null;
  if (path === 'scn.traffic.model' && v === 'custom' && !S.scn.traffic.flows.length) step2.actions.addFlow(null, () => {});
  const out = document.querySelector(`[data-out="${path}"]`);
  if (out) out.textContent = String(v).replace('.', ',');
  return true;
}

const actions = {
  ...step1.actions, ...step2.actions, ...results.actions, ...hist.actions,
  go: (el) => {
    const s = +el.dataset.step;
    if (s === 4 && !S.result) return;
    S.ui.view = 'new'; S.ui.step = s; S.ui.pendingLink = null; render(); scrollTo(0, 0);
  },
  run: () => results.runAnalysis(render),
  nav: async (el) => {
    S.ui.view = el.dataset.v; hideTip();
    if (S.ui.view === 'history') await hist.loadHistory();
    if (el.dataset.anchor) S.ui.q = '';
    render(); scrollTo(0, 0);
    const a = el.dataset.anchor && document.getElementById('g-' + el.dataset.anchor);
    if (a) { a.scrollIntoView({ block: 'center' }); a.style.background = '#EEF5FD'; }
  },
  exportChart: el => exp.exportChart(el.dataset.which, el.dataset.f),
  exportCSV: () => exp.tableCSV(),
  exportJSON: () => exp.scenarioJSON(),
  exportReport: () => exp.reportHTML(results.insightsHTML(S.result), results.tableHTML(S.result)),
};

async function safe(fn) {
  try { await fn(); } catch (e) { toast(e.message || 'Щось пішло не так'); render(); }
}

// ---------- події ----------
document.addEventListener('click', ev => {
  const t = ev.target;
  const tip = t.closest('.i');
  if (tip) return showTip(tip);
  if (!t.closest('#pop')) hideTip();
  if (t === document.getElementById('dlg')) return t.close();
  const act = t.closest('[data-act]');
  if (act && actions[act.dataset.act]) return safe(() => actions[act.dataset.act](act, render));
  if (S.ui.view !== 'new') return;
  const node = t.closest('[data-node]');
  if (S.ui.step === 1 && (t.closest('svg.net[data-canvas]') || t.closest('[data-edge]'))) return safe(() => step1.canvasClick(ev, render));
  if (S.ui.step === 2 && node) return safe(() => step2.nodeClick(+node.dataset.node, render));
  if (S.ui.step === 4 && node) return safe(async () => { await results.whatifToggle(+node.dataset.node); render(); });
});

document.addEventListener('input', ev => {
  const el = ev.target;
  if (el.matches('[data-live]')) applyValue(el);
  if (el.matches('[data-search]')) { S.ui.q = el.value; document.getElementById('gl-list').innerHTML = gloss.list(); }
});

document.addEventListener('change', ev => {
  const el = ev.target;
  safe(async () => {
    if (el.matches('[data-method]')) { _t(el.dataset.method, el.checked); return; }
    if (el.matches('[data-hsel]')) { hist.toggleSel(+el.dataset.hsel, el.checked); render(); return; }
    if (el.matches('[data-hname]')) { await hist.rename(+el.dataset.hname, el.value); return; }
    if (el.matches('[data-edge][data-field]')) { step1.editEdge(+el.dataset.edge, el.dataset.field, Number(el.value)); render(); return; }
    if (el.matches('[data-edge-field]')) { step1.editEdge(S.ui.selEdge, el.dataset.edgeField, Number(el.value)); render(); return; }
    if (el.matches('[data-flow][data-field]')) { step2.flowEdit(+el.dataset.flow, el.dataset.field, el.dataset.type === 'int' ? parseInt(el.value, 10) : Number(el.value)); return; }
    const set = applyValue(el);
    const after = el.dataset.actChange;
    if (after && actions[after]) { await actions[after](el, render); return; }
    if (set && el.hasAttribute('data-render')) render();
  });
});

document.addEventListener('mouseover', ev => { const b = ev.target.closest('.i'); if (b) showTip(b); });
document.addEventListener('focusin', ev => { const b = ev.target.closest('.i'); if (b) showTip(b); });
document.addEventListener('mouseout', ev => { if (ev.target.closest('.i') && document.activeElement !== ev.target) hideTip(); });
document.addEventListener('focusout', hideTip);
document.addEventListener('keydown', ev => { if (ev.key === 'Escape') hideNow(); });

// ---------- старт ----------
(async function init() {
  load(); readHash();
  try {
    S.glossary = await call('/api/glossary');
    S.gmap = Object.fromEntries(S.glossary.map(g => [g.id, g]));
    S.templates = await call('/api/templates').catch(() => []);
    if (!S.scn.network.nodes.length) { setNetwork(await call('/api/network/generate', { body: S.ui.gen })); S.scn.seed = S.ui.gen.seed; }
    if (S.ui.view === 'history') await hist.loadHistory();
  } catch (e) { toast(e.message); }
  render();
})();
