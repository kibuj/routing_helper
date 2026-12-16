import { S, setNetwork, addNode, addEdge, removeNode, removeEdge, invalidate, nodeIds } from './state.js';
import { call, ApiError } from './api.js';
import { esc, info, plural, msgsHTML } from './ui.js';
import { networkSVG, pointFromEvent } from './network.js';

const TABS = [['generate', 'Згенерувати'], ['upload', 'Завантажити'], ['draw', 'Намалювати'], ['templates', 'Шаблони']];
const MODES = [['select', 'Вибір'], ['node', 'Вузол'], ['link', 'З’єднати'], ['erase', 'Видалити']];

export function steps(active) {
  const names = ['Мережа', 'Довіра й трафік', 'Методи й пріоритети', 'Результати'];
  return `<div class="steps">${names.map((t, i) => `<button ${i === 3 && !S.result ? 'disabled' : ''} class="${active === i + 1 ? 'on' : active > i + 1 ? 'done' : ''}" data-act="go" data-step="${i + 1}">${i + 1}. ${t}</button>`).join('')}</div>`;
}

function panel() {
  const u = S.ui;
  if (u.tab === 'generate') return `
    <div class="f"><div class="fl">Тип мережі ${info('topology_type')}</div>
      <select data-ui="gen.kind"><option value="geo" ${u.gen.kind === 'geo' ? 'selected' : ''}>Випадкова географічна</option>
      <option value="er" ${u.gen.kind === 'er' ? 'selected' : ''}>Erdős–Rényi</option><option value="ba" ${u.gen.kind === 'ba' ? 'selected' : ''}>Barabási–Albert</option></select></div>
    <div class="f"><div class="fl">Вузлів: <b data-out="ui.gen.n">${u.gen.n}</b> ${info('nodes_count')}</div>
      <input type="range" min="6" max="200" value="${u.gen.n}" data-ui="gen.n" data-live></div>
    <div class="f"><div class="fl">Seed (зерно) ${info('seed')}</div><input type="number" value="${u.gen.seed}" data-ui="gen.seed"></div>
    <button class="btn" data-act="generate">Згенерувати</button>`;
  if (u.tab === 'upload') return `
    <div class="f"><div class="fl">Файл мережі ${info('import_file')}</div>
      <input type="file" accept=".csv,.graphml,.xml,.json,.txt" data-act-change="import"></div>
    <p class="sm">Підтримуються GraphML (зокрема Topology Zoo), CSV зі стовпцями a, b, delay, capacity і JSON збереженого сценарію.</p>
    ${u.importError ? `<div class="err">${esc(u.importError)}</div>` : ''}`;
  if (u.tab === 'draw') return `
    <p class="sm">Оберіть дію й клацайте по схемі. «Вузол» — додає вузол у вибраному місці; «З’єднати» — клацніть два вузли; «Видалити» — клацніть вузол або канал; «Вибір» — клацніть канал, щоб змінити його параметри.</p>
    <div class="seg">${MODES.map(([k, t]) => `<button data-act="editMode" data-v="${k}" class="${u.editMode === k ? 'on' : ''}">${t}</button>`).join('')}</div>
    <div><button class="btn s sm2" data-act="emptyNet">Почати з порожньої схеми</button></div>`;
  return S.templates.length ? S.templates.map(t => `<div style="margin-bottom:12px"><button class="btn s" style="width:100%;text-align:left" data-act="template" data-id="${t.id}"><b>${esc(t.title)}</b><br><span class="sm">${esc(t.description)}</span></button></div>`).join('')
    : '<p class="sm">Шаблонів немає.</p>';
}

function edgeEditor() {
  const e = S.scn.network.edges[S.ui.selEdge];
  if (!e) return '';
  return `<div class="row-btns" style="align-items:end;margin-top:12px">
    <div class="f" style="margin:0"><div class="fl">Затримка ${info('edge_delay')}</div><input type="number" step="0.1" min="0.1" value="${e.delay}" data-edge-field="delay" style="width:110px"></div>
    <div class="f" style="margin:0"><div class="fl">Ємність ${info('edge_capacity')}</div><input type="number" step="0.5" min="0.1" value="${e.capacity}" data-edge-field="capacity" style="width:110px"></div>
    <button class="btn s sm2" data-act="delEdge" data-i="${S.ui.selEdge}">Видалити канал</button></div>`;
}

function edgeTable() {
  const L = S.scn.network.nodes, lab = id => esc(L.find(n => n.id === id)?.label ?? id + 1);
  const rows = S.scn.network.edges.slice(0, 400).map((e, i) => `<tr><td>${lab(e.a)} — ${lab(e.b)}</td>
    <td><input type="number" step="0.1" min="0.1" value="${e.delay}" data-edge="${i}" data-field="delay"></td>
    <td><input type="number" step="0.5" min="0.1" value="${e.capacity}" data-edge="${i}" data-field="capacity"></td>
    <td><button class="x" data-act="delEdge" data-i="${i}" aria-label="Видалити канал">×</button></td></tr>`).join('');
  return `<section class="card"><h3>Канали</h3><p class="sub">Затримка й ємність кожного каналу можна змінити.</p>
    <div class="scroll"><table><tr><th>Канал</th><th>Затримка ${info('edge_delay')}</th><th>Ємність ${info('edge_capacity')}</th><th></th></tr>${rows}</table></div></section>`;
}

export function view() {
  const n = S.scn.network, u = S.ui;
  return `${steps(1)}${msgsHTML()}
  <div class="grid split">
    <section class="card"><h3>Ваша мережа</h3>
      <p class="sub">${n.nodes.length} ${plural(n.nodes.length, 'вузол', 'вузли', 'вузлів')}, ${n.edges.length} ${plural(n.edges.length, 'канал', 'канали', 'каналів')}. Товща лінія — більша ємність.</p>
      ${networkSVG(n, { canvasClick: u.tab === 'draw', click: u.tab === 'draw', edgeClick: u.tab === 'draw', selEdge: u.selEdge })}
      ${u.tab === 'draw' ? edgeEditor() : ''}
      <div class="legend"><span><i class="dot"></i>Вузол ${info('node')}</span><span><i class="ln" style="border-color:#C9D0DA"></i>Канал</span></div>
    </section>
    <div class="stack">
      <section class="card"><div class="tabs">${TABS.map(([k, t]) => `<button data-act="tab" data-v="${k}" class="${u.tab === k ? 'on' : ''}">${t}</button>`).join('')}</div>${panel()}</section>
      ${n.edges.length ? edgeTable() : ''}
    </div>
  </div>
  <div class="bar"><span></span><button class="btn" data-act="go" data-step="2" ${n.nodes.length < 3 ? 'disabled' : ''}>Далі</button></div>`;
}

async function applyNet(p) {
  try { setNetwork(await p); S.ui.importError = null; } catch (e) { S.ui.importError = e.message; if (!(e instanceof ApiError)) throw e; }
}

export const actions = {
  tab: (el, r) => { S.ui.tab = el.dataset.v; r(); },
  editMode: (el, r) => { S.ui.editMode = el.dataset.v; S.ui.pendingLink = null; r(); },
  generate: async (_, r) => { await applyNet(call('/api/network/generate', { body: S.ui.gen })); S.scn.seed = S.ui.gen.seed; r(); },
  emptyNet: (_, r) => { setNetwork({ nodes: [], edges: [] }); S.ui.pendingLink = null; r(); },
  template: async (el, r) => { await applyNet(call('/api/templates/' + el.dataset.id)); r(); },
  delEdge: (el, r) => { removeEdge(+el.dataset.i); r(); },
  import: async (el, r) => {
    const f = el.files[0]; if (!f) return;
    const form = new FormData(); form.append('file', f);
    try {
      const res = await call('/api/import', { form });
      if (res.kind === 'scenario') { S.scn = res.scenario; invalidate(); S.msgs = { errors: [], warnings: ['Сценарій завантажено з файлу.'] }; }
      else setNetwork(res);
      S.ui.importError = null;
    } catch (e) { S.ui.importError = e.message; }
    r();
  },
};

/** Клік по схемі на кроці 1 (режим малювання). */
export function canvasClick(ev, r) {
  const u = S.ui, node = ev.target.closest('[data-node]'), edge = ev.target.closest('[data-edge]');
  const svg = ev.target.closest('svg.net');
  if (u.tab !== 'draw') return;
  if (u.editMode === 'node' && !node && !edge) { const p = pointFromEvent(svg, ev); addNode(p.x, p.y); return r(); }
  if (u.editMode === 'link' && node) {
    const id = +node.dataset.node;
    if (u.pendingLink == null) u.pendingLink = id; else { addEdge(u.pendingLink, id); u.pendingLink = null; }
    return r();
  }
  if (u.editMode === 'erase') { if (node) removeNode(+node.dataset.node); else if (edge) removeEdge(+edge.dataset.edge); else return; return r(); }
  if (u.editMode === 'select' && edge) { u.selEdge = +edge.dataset.edge; r(); }
}

export function editEdge(i, field, value) {
  const e = S.scn.network.edges[i];
  if (e && value > 0) { e[field] = value; S.scn.network.generator = null; invalidate(); }
}
export { nodeIds };
