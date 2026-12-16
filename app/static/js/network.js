import { esc } from './ui.js';

const W = 900, H = 520, PAD = 44;
const X = n => PAD + n.x * (W - 2 * PAD);
const Y = n => PAD + n.y * (H - 2 * PAD);

/**
 * Схема мережі. opts:
 *  untrusted:Set, click:bool, edgeStyle:(index,edge)=>{color,width,dash,opacity}, selected:Set(вузли), selEdge:int,
 *  mark:Set(вузли «що, якщо»), labels:bool
 */
export function networkSVG(net, opts = {}) {
  const { nodes, edges } = net;
  const byId = new Map(nodes.map(n => [n.id, n]));
  const un = opts.untrusted || new Set();
  const r = nodes.length > 120 ? 3.5 : nodes.length > 50 ? 5 : 8;
  const showLabels = opts.labels ?? nodes.length <= 40;
  const lines = edges.map((e, i) => {
    const a = byId.get(e.a), b = byId.get(e.b);
    if (!a || !b) return '';
    const st = opts.edgeStyle ? opts.edgeStyle(i, e) : {};
    const w = st.width ?? 1 + Math.min(3, (e.capacity || 1) * 0.8);
    const sel = opts.selEdge === i;
    return `<line x1="${X(a)}" y1="${Y(a)}" x2="${X(b)}" y2="${Y(b)}" stroke="${sel ? '#1F7AE0' : st.color || '#C9D0DA'}" stroke-width="${sel ? w + 1.5 : w}" ${st.dash ? `stroke-dasharray="${st.dash}"` : ''} stroke-linecap="round" opacity="${st.opacity ?? 1}"/>` +
      (opts.edgeClick ? `<line data-edge="${i}" x1="${X(a)}" y1="${Y(a)}" x2="${X(b)}" y2="${Y(b)}" stroke="transparent" stroke-width="14" style="cursor:pointer"/>` : '');
  }).join('');
  const dots = nodes.map(n => {
    const bad = un.has(n.id), mark = opts.mark?.has(n.id), sel = opts.selected?.has(n.id);
    return `<circle ${opts.click ? `data-node="${n.id}"` : ''} cx="${X(n)}" cy="${Y(n)}" r="${r + (mark || sel ? 2 : 0)}"
      fill="${bad ? '#E02020' : mark ? '#FFE3A8' : '#fff'}" stroke="${bad ? '#8B0A0A' : mark ? '#B8860B' : sel ? '#1F7AE0' : '#1A1A1A'}" stroke-width="${sel || mark ? 2.5 : 1.5}"><title>${esc(n.label ?? n.id + 1)}${bad ? ' — недовірений' : ''}</title></circle>` +
      (showLabels ? `<text x="${X(n)}" y="${Y(n) + r + 11}" text-anchor="middle">${esc(n.label ?? n.id + 1)}</text>` : '');
  }).join('');
  return `<svg class="net ${opts.click || opts.canvasClick ? '' : 'static'}" viewBox="0 0 ${W} ${H}" ${opts.canvasClick ? 'data-canvas="1"' : ''} role="img" aria-label="Схема мережі">${lines}${dots}</svg>`;
}

/** Координати кліку в нормованих [0,1]. */
export function pointFromEvent(svg, ev) {
  const pt = svg.createSVGPoint();
  pt.x = ev.clientX; pt.y = ev.clientY;
  const p = pt.matrixTransform(svg.getScreenCTM().inverse());
  const c = v => Math.max(0, Math.min(1, v));
  return { x: c((p.x - PAD) / (W - 2 * PAD)), y: c((p.y - PAD) / (H - 2 * PAD)) };
}
