import { S, invalidate, hasRandom, labelOf, nodeIds } from './state.js';
import { call } from './api.js';
import { esc, info, plural, msgsHTML } from './ui.js';
import { networkSVG } from './network.js';
import { steps } from './step1.js';

const MODELS = [['uniform', 'Рівномірний'], ['gravity', 'Гравітаційний'], ['hotspot', 'Усі до одного вузла'], ['custom', 'Власні потоки']];

function nodeOptions(sel) {
  return S.scn.network.nodes.map(n => `<option value="${n.id}" ${n.id === sel ? 'selected' : ''}>${esc(n.label)}</option>`).join('');
}

function trafficCard() {
  const t = S.scn.traffic;
  const flows = t.flows.map((f, i) => `<tr>
    <td><select data-flow="${i}" data-field="src" data-type="int">${nodeOptions(f.src)}</select></td>
    <td><select data-flow="${i}" data-field="dst" data-type="int">${nodeOptions(f.dst)}</select></td>
    <td><input type="number" min="0.001" step="any" value="${f.volume}" data-flow="${i}" data-field="volume"></td>
    <td><button class="x" data-act="delFlow" data-i="${i}" aria-label="Видалити потік">×</button></td></tr>`).join('');
  return `<section class="card"><h3>Трафік</h3><p class="sub">Між якими вузлами йдуть потоки даних.</p>
    <div class="f"><div class="fl">Модель трафіку ${info('traffic_model')}</div>
      <select data-bind="scn.traffic.model" data-render>${MODELS.map(([k, v]) => `<option value="${k}" ${t.model === k ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
    ${t.model === 'hotspot' ? `
      <div class="f"><div class="fl">Вузол-призначення ${info('hotspot_node')}</div><select data-bind="scn.traffic.hotspot" data-type="int">${nodeOptions(t.hotspot)}</select></div>
      <div class="f"><div class="fl">Частка потоків до нього: <b data-out="scn.traffic.hotspot_share">${t.hotspot_share}</b>% ${info('hotspot_node')}</div>
        <input type="range" min="10" max="90" step="5" value="${t.hotspot_share}" data-bind="scn.traffic.hotspot_share" data-live></div>` : ''}
    ${t.model === 'custom' ? `
      <div class="fl">Потоки ${info('flow')}</div>
      <div class="scroll"><table><tr><th>Від</th><th>До</th><th>Обсяг ${info('flow_volume')}</th><th></th></tr>${flows}</table></div>
      <div class="row-btns"><button class="btn s sm2" data-act="addFlow">Додати потік</button>
        <label class="btn s sm2" style="cursor:pointer">Завантажити CSV<input type="file" accept=".csv,.txt" hidden data-act-change="importFlows"></label></div>
      ${S.ui.flowError ? `<div class="err">${esc(S.ui.flowError)}</div>` : ''}
      <label class="ck"><input type="checkbox" ${t.absolute ? 'checked' : ''} data-bind="scn.traffic.absolute" data-render> Абсолютні обсяги ${info('absolute_mode')}</label>` : ''}
    <div class="f" style="margin-top:12px"><div class="fl">Рівень навантаження λ: <b data-out="scn.traffic.load">${String(t.load).replace('.', ',')}</b> ${info('lambda')}</div>
      <input type="range" min="0.1" max="1.5" step="0.1" value="${t.load}" data-bind="scn.traffic.load" data-live ${t.absolute ? 'disabled' : ''}></div>
  </section>`;
}

export function view() {
  const n = S.scn.network, un = new Set(S.scn.trust.untrusted), tr = S.scn.trust, u = S.ui;
  return `${steps(2)}${msgsHTML()}
  <div class="grid split">
    <section class="card"><h3>Довіра</h3>
      <p class="sub">Клацніть по вузлу, щоб змінити його стан. Недовірених: <b>${un.size}</b> із ${n.nodes.length}${hasRandom() ? ` · випадкова вибірка (${tr.random_share != null ? tr.random_share + '%' : 'зона, радіус ' + tr.random_zone}) для кожного повтору` : ''}.</p>
      ${networkSVG(n, { untrusted: un, click: true })}
      <div class="legend"><span><i class="dot"></i>Вузол ${info('node')}</span><span><i class="dot u"></i>Недовірений вузол ${info('untrusted_node')}</span>
        <span>Транзитний вузол ${info('transit_node')}</span></div>
    </section>
    <div class="stack">
      <section class="card"><h3>Інструменти довіри</h3><p class="sub">Що робить клік і швидкі способи позначити вузли.</p>
        <div class="f"><div class="fl">Клік по вузлу ${info('untrusted_node')}</div><select data-ui="tool" data-render>
          <option value="one" ${u.tool === 'one' ? 'selected' : ''}>Змінити один вузол</option><option value="zone" ${u.tool === 'zone' ? 'selected' : ''}>Зона навколо вузла</option></select></div>
        <div class="f"><div class="fl">Радіус зони, хопів ${info('zone_radius')}</div><input type="number" min="0" max="5" value="${u.zone}" data-ui="zone"></div>
        <div class="fr"><div class="f"><div class="fl">Випадкових, % ${info('random_share')}</div><input type="number" min="0" max="50" value="${u.pct}" data-ui="pct"></div>
          <div class="f"><div class="fl">Найвпливовіших, % ${info('by_centrality')}</div><input type="number" min="1" max="50" value="${u.centPct}" data-ui="centPct"></div></div>
        <label class="ck"><input type="checkbox" ${u.randomEach ? 'checked' : ''} data-ui="randomEach"> Нова випадкова вибірка для кожного повтору</label>
        <div class="row-btns"><button class="btn s sm2" data-act="trustRandom">Випадкові</button><button class="btn s sm2" data-act="trustCent">Найвпливовіші</button>
          <button class="btn s sm2" data-act="trustRandZone">Випадкова зона</button>
          <button class="btn s sm2" data-act="trustClear">Очистити ${info('clear_trust')}</button></div>
      </section>
      ${trafficCard()}
    </div>
  </div>
  <div class="bar"><button class="btn s" data-act="go" data-step="1">Назад</button><button class="btn" data-act="go" data-step="3">Далі</button></div>`;
}

const netPayload = () => ({ nodes: S.scn.network.nodes, edges: S.scn.network.edges });
const setTrust = (list, share = null, zone = null) => { S.scn.trust = { untrusted: list, random_share: share, random_zone: zone }; invalidate(); };

export const actions = {
  trustRandom: async (_, r) => {
    const res = await call('/api/trust/tool', { body: { network: netPayload(), tool: 'random', share: S.ui.pct, seed: S.scn.seed } });
    setTrust(res.untrusted, S.ui.randomEach ? S.ui.pct : null); r();
  },
  trustRandZone: async (_, r) => {
    const res = await call('/api/trust/tool', { body: { network: netPayload(), tool: 'random_zone', radius: S.ui.zone, seed: S.scn.seed } });
    setTrust(res.untrusted, null, S.ui.randomEach ? S.ui.zone : null); r();
  },
  trustCent: async (_, r) => {
    const res = await call('/api/trust/tool', { body: { network: netPayload(), tool: 'centrality', percent: S.ui.centPct } });
    setTrust(res.untrusted); r();
  },
  trustClear: (_, r) => { setTrust([]); r(); },
  addFlow: (_, r) => {
    const ids = nodeIds();
    if (ids.length > 1) S.scn.traffic.flows.push({ src: ids[0], dst: ids[1], volume: 1 });
    invalidate(); r();
  },
  delFlow: (el, r) => { S.scn.traffic.flows.splice(+el.dataset.i, 1); invalidate(); r(); },
  importFlows: async (el, r) => {
    const f = el.files[0]; if (!f) return;
    const form = new FormData();
    form.append('file', f); form.append('kind', 'flows');
    form.append('labels', JSON.stringify(S.scn.network.nodes.map(n => n.label)));
    try {
      const res = await call('/api/import', { form });
      S.scn.traffic.flows = res.flows.map(x => ({ src: S.scn.network.nodes[x.src].id, dst: S.scn.network.nodes[x.dst].id, volume: x.volume }));
      S.ui.flowError = null; invalidate();
    } catch (e) { S.ui.flowError = e.message; }
    r();
  },
};

/** Клік по вузлу на кроці 2. */
export async function nodeClick(id, r) {
  const t = S.scn.trust;
  if (S.ui.tool === 'zone') {
    const res = await call('/api/trust/tool', { body: { network: netPayload(), tool: 'zone', center: id, radius: S.ui.zone } });
    setTrust([...new Set([...t.untrusted, ...res.untrusted])], t.random_share);
  } else {
    const has = t.untrusted.includes(id);
    setTrust(has ? t.untrusted.filter(x => x !== id) : [...t.untrusted, id], null);
  }
  r();
}

export function flowEdit(i, field, v) {
  const f = S.scn.traffic.flows[i]; if (f) { f[field] = v; invalidate(); }
}
export { labelOf, plural };
