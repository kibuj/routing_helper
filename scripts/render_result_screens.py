"""Render evidence screenshots from the consolidated, generated results table."""
import csv
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "screens"

def table(rows, cols):
    head = "".join(f"<th>{c}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{float(r[c]):.4g}</td>" if c in {"MLU","UTN","UTS","reach","runtime"} else f"<td>{r[c]}</td>" for c in cols) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

def page(title, subtitle, rows, cols):
    return f"""<html><meta charset='utf-8'><style>body{{font-family:Arial;margin:52px;color:#0f172a}}h1{{font-size:28px}}p{{color:#475569}}table{{border-collapse:collapse;width:100%;font-size:16px}}th{{background:#1d4ed8;color:white}}th,td{{border:1px solid #cbd5e1;padding:10px;text-align:left}}tr:nth-child(even){{background:#f8fafc}}.tag{{color:#166534;font-weight:bold}}</style><body><h1>{title}</h1><p>{subtitle}</p><p class='tag'>Автоматично обчислено ядром застосунку. Джерело: results.csv</p>{table(rows,cols)}</body></html>"""

def main():
    rows=list(csv.DictReader((ROOT/'results'/'results.csv').open(encoding='utf-8-sig')))
    picks={
      'E1_MLU_lambda':([r for r in rows if r['experiment']=='E1'], ['scenario','method','lambda','MLU','util_p95']),
      'E3_UTN_random20':([r for r in rows if r['experiment']=='E3' and 'random20' in r['scenario']], ['scenario','method','UTN','reach','stretch']),
      'E5_hotspot_random20':([r for r in rows if r['experiment']=='E5' and 'random20_hotspot_lam0.9' in r['scenario']], ['scenario','method','MLU','UTS','reach']),
      'E6_scaling':([r for r in rows if r['experiment']=='E6'], ['scenario','method','runtime','MLU']),
    }
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for name,(sel,cols) in picks.items():
            pg=browser.new_page(viewport={'width':1400,'height':900},device_scale_factor=1)
            pg.set_content(page('Результати експерименту '+name.replace('_',' — '), 'Таблиця показників для курсової роботи',sel,cols))
            pg.screenshot(path=OUT/f'{name}.png',full_page=True)
        browser.close()

if __name__=='__main__': main()
