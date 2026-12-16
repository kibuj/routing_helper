import { S } from './state.js';
import { download, toast } from './ui.js';
import { lineOption, radarOption, svgString } from './charts.js';

// Імена файлів беруться з поля «Назва аналізу», напр. E3_geo50_random20_lam0.3 → E3_geo50_random20_lam0.3.json / .csv / -profil.png
const base = () => (S.scn.name || 'analiz').trim().replace(/[\\/:*?"<>|\s]+/g, '_');

function svgToPng(svg, w, h, scale = 2) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml;charset=utf-8' }));
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = w * scale; c.height = h * scale;
      const g = c.getContext('2d');
      g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
      g.drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      c.toBlob(b => (b ? resolve(b) : reject(new Error('png'))), 'image/png');
    };
    img.onerror = () => reject(new Error('svg'));
    img.src = url;
  });
}

export async function exportChart(which, format) {
  const opt = which === 'radar' ? radarOption(S.result, { exp: true }) : lineOption(S.sweep, { exp: true });
  const [w, h] = which === 'radar' ? [760, 620] : [900, 520];
  const name = `${base()}-${which === 'radar' ? 'profil' : 'zalezhnist'}`;
  let svg = svgString(opt, w, h);
  if (!svg.includes('xmlns=')) svg = svg.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
  if (format === 'svg') return download(`${name}.svg`, svg, 'image/svg+xml');
  try { download(`${name}.png`, await svgToPng(svg, w, h, 2), 'image/png'); } catch { toast('Не вдалося створити PNG'); }
}

export const METRIC_ROWS = [
  ['Оцінки', null],
  ['score', 'Загальна оцінка', 'score', 1, 1], ['crit:trust', 'Безпека', 'crit_trust', 1, 1], ['crit:length', 'Довжина шляхів', 'crit_length', 1, 1],
  ['crit:load', 'Завантаження', 'crit_load', 1, 1], ['crit:reach', 'Досяжність', 'crit_reach', 1, 1], ['crit:stability', 'Стабільність', 'crit_stability', 1, 1],
  ['Безпека', null],
  ['UTN', 'Недовірені транзитні вузли на шляху', 'UTN', 2, -1], ['UTP', 'Шляхи з недовіреним транзитом, %', 'UTP', 'p', -1], ['UTS', 'Трафік через недовірені вузли, %', 'UTS', 'p', -1],
  ['Довжина й затримка', null],
  ['hops', 'Середня довжина шляху, хопів', 'hops', 2, -1], ['stretch', 'Подовження шляху', 'stretch', 2, -1], ['delay', 'Середня затримка', 'delay', 2, -1],
  ['Завантаження каналів', null],
  ['MLU', 'Максимальне завантаження (MLU)', 'MLU', 2, -1], ['util_avg', 'Середнє завантаження', 'util_avg', 2, -1], ['util_p95', 'Завантаження, 95-й перцентиль', 'util_p95', 2, -1],
  ['overloaded_links', 'Перевантажених каналів', 'overloaded_links', 0, -1], ['overloaded_flow_share', 'Потоків через перевантажені канали, %', 'overloaded_flow_share', 'p', -1],
  ['Досяжність і час', null],
  ['reach', 'Досяжність, %', 'reach', 'p', 1], ['runtime', 'Час розрахунку, мс', 'runtime', 1, -1],
];

export function cellStat(res, m, key) {
  const d = res.methods[m];
  if (key === 'score') return d.score;
  if (key.startsWith('crit:')) return d.criteria[key.slice(5)] || null;
  return d.metrics[key];
}

export function tableCSV() {
  const res = S.result, rows = [['Показник', ...res.selected.flatMap(m => [m, `${m} ±ДІ`])]];
  for (const r of METRIC_ROWS) {
    if (r[1] === null) continue;
    const cells = res.selected.flatMap(m => {
      const s = cellStat(res, m, r[0]); if (!s) return ['', ''];
      const k = r[3] === 'p' ? 100 : 1;
      return [(s.mean * k).toFixed(3), (s.ci * k).toFixed(3)];
    });
    if (cells.some(c => c !== '')) rows.push([r[1], ...cells]);
  }
  const q = v => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  download(`${base()}.csv`, '\ufeff' + rows.map(r => r.map(q).join(',')).join('\n'), 'text/csv;charset=utf-8');
}

export function scenarioJSON() {
  download(`${base()}.json`, JSON.stringify(S.scn, null, 2), 'application/json');
}

export function reportHTML(insightsHtml, tableHtml) {
  const res = S.result;
  const charts = [svgString(radarOption(res, { exp: true }), 760, 620)];
  if (S.sweep) charts.unshift(svgString(lineOption(S.sweep, { exp: true }), 900, 520));
  const best = res.ranked[0];
  const html = `<!doctype html><html lang="uk"><meta charset="utf-8"><title>Звіт: ${S.scn.name}</title>
<style>body{font:14px/1.5 "IBM Plex Sans",system-ui,sans-serif;max-width:980px;margin:32px auto;padding:0 20px;color:#111827}
h1{font-size:22px}h2{font-size:16px;margin-top:28px}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:6px 8px;border-top:1px solid #E8EBF0;text-align:right}
th:first-child,td:first-child{text-align:left}th{color:#6B7280;font-weight:500}svg{max-width:100%;height:auto}.g td{background:#F8F9FB;font-weight:600}p{max-width:80ch}</style>
<h1>Порівняння методів маршрутизації</h1>
<p>Сценарій «${S.scn.name}», ${new Date().toLocaleDateString('uk-UA')}. Вузлів: ${res.meta.n}, каналів: ${res.meta.edges}, недовірених: ${Math.round(res.meta.untrusted_mean)}, λ = ${String(res.meta.load).replace('.', ',')}, повторень: ${res.meta.repeats}.
Еталон: ${res.reference}. Найкращий за вашими пріоритетами: <b>${best}</b> (${Math.round(res.methods[best].score.mean)}, ${res.methods[best].grade}).</p>
<h2>Висновки</h2>${insightsHtml}<h2>Показники</h2>${tableHtml}<h2>Графіки</h2>${charts.join('')}
<h2>Сценарій (JSON)</h2><pre style="white-space:pre-wrap;font-size:11px;background:#F8F9FB;padding:12px;border-radius:8px">${JSON.stringify({ ...S.scn, network: { nodes: `[${S.scn.network.nodes.length}]`, edges: `[${S.scn.network.edges.length}]` } }, null, 1)}</pre></html>`;
  download(`${base()}.html`, html, 'text/html;charset=utf-8');
}
