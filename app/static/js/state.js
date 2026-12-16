// Єдиний стан застосунку. Сценарій (S.scn) — це той самий JSON, що йде в API й експортується.
const KEY = 'rh_state_v1';

export const METHOD_IDS = ['M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'M8'];

export function defaultScenario() {
  return {
    name: 'Новий аналіз',
    network: { nodes: [], edges: [], generator: null },
    trust: { untrusted: [], random_share: null },
    traffic: { model: 'uniform', hotspot: null, hotspot_share: 50, flows: [], load: 0.7, absolute: false },
    methods: ['M1', 'M6', 'M7', 'M8'],
    params: { penalty: 10, beta: 2, cref: null },
    reference: 'M1',
    weights: { trust: 3, length: 3, load: 3, reach: 3, stability: 3 },
    repeats: 10, seed: 1, vary_network: false, whatif: null,
  };
}

function defaultUI() {
  return {
    step: 1, view: 'new', tab: 'generate', gen: { kind: 'geo', n: 30, seed: 1 },
    tool: 'one', zone: 1, pct: 20, randomEach: false, centPct: 10, editMode: 'select', selEdge: null,
    sweepCfg: { axis: 'lambda', metric: 'score', start: 0.2, stop: 1.2, points: 6 },
    routesMethod: null, routesRoot: null, routesCompare: false, whatifNodes: [], q: '', histSel: [],
    importError: null,
  };
}

export const S = {
  scn: defaultScenario(), ui: defaultUI(), result: null, sweep: null, whatif: null, routes: null,
  glossary: [], gmap: {}, templates: [], busy: null, msgs: { errors: [], warnings: [] }, history: [],
};

export function load() {
  try {
    const raw = JSON.parse(sessionStorage.getItem(KEY) || 'null');
    if (!raw) return;
    S.scn = { ...defaultScenario(), ...raw.scn };
    S.ui = { ...defaultUI(), ...raw.ui, importError: null };
    S.result = raw.result || null; S.sweep = raw.sweep || null; S.whatif = raw.whatif || null;
  } catch { /* порожній або пошкоджений стан — починаємо з нуля */ }
}

export function save() {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ scn: S.scn, ui: S.ui, result: S.result, sweep: S.sweep, whatif: S.whatif }));
  } catch { /* сховище переповнене — не критично */ }
}

export function reset() {
  S.scn = defaultScenario(); S.ui = defaultUI(); S.result = S.sweep = S.whatif = S.routes = null;
  S.msgs = { errors: [], warnings: [] };
}

/** Будь-яка зміна сценарію робить попередній результат застарілим. */
export function invalidate() { S.result = null; S.sweep = null; S.whatif = null; S.routes = null; S.scn.whatif = null; }

export function setNetwork(net) {
  S.scn.network = { nodes: net.nodes, edges: net.edges, generator: net.generator || null };
  S.scn.trust = { untrusted: [], random_share: null };
  S.scn.traffic.hotspot = net.nodes.length ? net.nodes[0].id : null;
  S.scn.traffic.flows = [];
  if (S.scn.traffic.model === 'custom') S.scn.traffic.model = 'uniform';
  S.ui.selEdge = null; S.ui.whatifNodes = [];
  S.msgs = { errors: [], warnings: net.warnings || [] };
  invalidate();
}

export const nodeIds = () => S.scn.network.nodes.map(n => n.id);
export const labelOf = id => (S.scn.network.nodes.find(n => n.id === id) || {}).label ?? String(id + 1);

// ---- редагування мережі ----
export function addNode(x, y) {
  const id = S.scn.network.nodes.reduce((m, n) => Math.max(m, n.id), -1) + 1;
  S.scn.network.nodes.push({ id, x, y, label: String(id + 1) });
  S.scn.network.generator = null; invalidate();
  return id;
}

export function addEdge(a, b) {
  if (a === b) return false;
  const ns = S.scn.network.nodes, A = ns.find(n => n.id === a), B = ns.find(n => n.id === b);
  const exists = S.scn.network.edges.some(e => (e.a === a && e.b === b) || (e.a === b && e.b === a));
  if (exists || !A || !B) return false;
  const d = Math.hypot(A.x - B.x, A.y - B.y);
  S.scn.network.edges.push({ a, b, delay: +(d * 10 + 1).toFixed(1), capacity: 1 });
  S.scn.network.generator = null; invalidate();
  return true;
}

export function removeEdge(i) { S.scn.network.edges.splice(i, 1); S.scn.network.generator = null; S.ui.selEdge = null; invalidate(); }

export function removeNode(id) {
  const n = S.scn.network;
  n.nodes = n.nodes.filter(x => x.id !== id);
  n.edges = n.edges.filter(e => e.a !== id && e.b !== id);
  n.generator = null;
  S.scn.trust.untrusted = S.scn.trust.untrusted.filter(x => x !== id);
  S.scn.traffic.flows = S.scn.traffic.flows.filter(f => f.src !== id && f.dst !== id);
  if (S.scn.traffic.hotspot === id) S.scn.traffic.hotspot = n.nodes[0]?.id ?? null;
  S.ui.selEdge = null; invalidate();
}

export function setPath(path, value) {
  const keys = path.split('.');
  let o = S;
  for (let i = 0; i < keys.length - 1; i++) o = o[keys[i]];
  o[keys[keys.length - 1]] = value;
}

export const hasRandom = () => (S.scn.trust.random_share ?? null) !== null || (S.scn.trust.random_zone ?? null) !== null;

// ---- адреса: крок і невеликий сценарій у хеші, щоб сторінкою можна було поділитися ----
const enc = o => btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const dec = s => JSON.parse(decodeURIComponent(escape(atob(s.replace(/-/g, '+').replace(/_/g, '/')))));

export function writeHash() {
  let h = S.ui.view === 'new' ? `#/new/${S.ui.step === 4 ? 'results' : S.ui.step}` : `#/${S.ui.view}`;
  if (S.ui.view === 'new' && S.scn.network.nodes.length) {
    const s = enc(S.scn);
    if (s.length < 7000) h += `?s=${s}`;
  }
  if (location.hash !== h) history.replaceState(null, '', h);
}

export function readHash() {
  const m = location.hash.match(/^#\/(new|history|glossary)(?:\/(\d|results))?(?:\?s=(.+))?$/);
  if (!m) return;
  S.ui.view = m[1];
  if (m[2]) S.ui.step = m[2] === 'results' ? 4 : +m[2];
  if (m[3]) { try { S.scn = { ...defaultScenario(), ...dec(m[3]) }; } catch { /* битий посилання */ } }
}
