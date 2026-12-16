// Графіки на ECharts (локально, SVG-рендерер). Однакові опції для екрана й для експорту.
import { SERIES, fmt } from './ui.js';
import { S } from './state.js';

const FONT = "'IBM Plex Sans', system-ui, sans-serif";
const GRID = '#EEF0F4';
export const charts = {};

export function disposeCharts() { Object.values(charts).forEach(c => c.dispose()); for (const k in charts) delete charts[k]; }

export function lineOption(sw, { exp = false } = {}) {
  const methods = Object.keys(sw.series);
  const cats = sw.x.map(v => fmt(v, v % 1 === 0 ? 0 : 2));
  const isScore = sw.metric === 'score';
  const series = [];
  for (const m of methods) {
    const d = sw.series[m], color = SERIES[m];
    series.push({ name: m, type: 'line', data: d.mean, symbolSize: 6, lineStyle: { width: 2, color }, itemStyle: { color }, z: 3 });
    if (d.ci.some(c => c > 1e-9)) {
      series.push({ name: m + ' (низ ДІ)', type: 'line', data: d.mean.map((v, i) => v - d.ci[i]), stack: 'ci' + m, symbol: 'none', lineStyle: { opacity: 0 }, silent: true, tooltip: { show: false }, z: 1 });
      series.push({ name: m + ' (ДІ)', type: 'line', data: d.ci.map(c => 2 * c), stack: 'ci' + m, symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color, opacity: 0.12 }, silent: true, tooltip: { show: false }, z: 1 });
    }
  }
  return {
    animation: !exp, textStyle: { fontFamily: FONT },
    color: methods.map(m => SERIES[m]),
    title: exp ? { text: `${sw.metric_label} від параметра «${sw.axis_label}»`, left: 12, top: 8, textStyle: { fontSize: 15, fontWeight: 600, fontFamily: FONT } } : undefined,
    legend: exp ? { data: methods, top: 36, left: 12, textStyle: { fontFamily: FONT } } : { show: false },
    grid: { left: exp ? 56 : 44, right: 20, top: exp ? 72 : 14, bottom: exp ? 52 : 34 },
    tooltip: { trigger: 'axis', textStyle: { fontFamily: FONT, fontSize: 12 }, formatter: ps => {
      const rows = ps.filter(p => !p.seriesName.includes('ДІ')).map(p => `${p.marker}${p.seriesName}: <b>${fmt(p.value, isScore ? 1 : 2)}</b>`);
      return `${sw.axis_label}: ${ps[0].axisValueLabel}<br>${rows.join('<br>')}`;
    } },
    xAxis: { type: 'category', data: cats, boundaryGap: false, name: exp ? sw.axis_label : '', nameLocation: 'middle', nameGap: 32,
      axisLine: { lineStyle: { color: '#D9DEE6' } }, axisTick: { show: false }, axisLabel: { color: '#6B7280', fontWeight: 500, fontSize: 11 } },
    yAxis: { type: 'value', min: isScore ? 0 : (sw.metric === 'hops' || sw.metric === 'stretch' ? undefined : 0), max: isScore ? 100 : undefined,
      name: exp ? sw.metric_label : '', nameTextStyle: { align: 'left' }, splitLine: { lineStyle: { color: GRID } }, axisLabel: { color: '#6B7280', fontSize: 11 } },
    series,
  };
}

export function radarOption(res, { exp = false } = {}) {
  const methods = res.selected;
  return {
    animation: !exp, textStyle: { fontFamily: FONT }, color: methods.map(m => SERIES[m]),
    title: exp ? { text: 'Профіль методів за критеріями, 0–100%', left: 12, top: 8, textStyle: { fontSize: 15, fontWeight: 600, fontFamily: FONT } } : undefined,
    legend: exp ? { data: methods, top: 36, left: 12 } : { show: false },
    tooltip: { textStyle: { fontFamily: FONT, fontSize: 12 } },
    radar: {
      shape: 'circle', radius: exp ? '66%' : '68%', center: ['50%', exp ? '56%' : '52%'], splitNumber: 4,
      indicator: res.radar.axes.map(a => ({ name: a.label, max: 100 })),
      axisName: { color: '#6B7280', fontSize: 11 },
      splitLine: { lineStyle: { color: '#E3E7ED' } }, splitArea: { show: false }, axisLine: { lineStyle: { color: '#E3E7ED' } },
      axisLabel: { show: true, color: '#9CA3AF', fontSize: 9, formatter: v => v + '%' },
    },
    series: [{ type: 'radar', symbol: 'none', data: methods.map(m => ({
      name: m, value: res.radar.series[m].map(v => Math.max(0, v)),
      lineStyle: { width: 1.8, color: SERIES[m] }, itemStyle: { color: SERIES[m] }, areaStyle: { color: SERIES[m], opacity: 0.05 },
    })) }],
  };
}

export function mount(id, option) {
  const el = document.getElementById(id);
  if (!el || !window.echarts) return;
  const c = echarts.init(el, null, { renderer: 'svg' });
  c.setOption(option);
  charts[id] = c;
}

export function mountResults() {
  if (!S.result) return;
  mount('chart-radar', radarOption(S.result));
  if (S.sweep) mount('chart-line', lineOption(S.sweep));
}

let rz;
window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => Object.values(charts).forEach(c => c.resize()), 120); });

/** SVG-рядок діаграми фіксованого розміру (для експорту та звіту). */
export function svgString(option, w = 900, h = 520) {
  const c = echarts.init(null, null, { renderer: 'svg', ssr: true, width: w, height: h });
  c.setOption({ ...option, animation: false });
  const s = c.renderToSVGString();
  c.dispose();
  return s;
}
