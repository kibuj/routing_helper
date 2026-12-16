"""Run the course-work experiment plan with the application's own analysis core.

Writes reproducible JSON scenarios, per-run CSVs, a consolidated results.csv and
SVG figures to results/.  The scenarios intentionally retain every limitation of
the implemented dashboard; departures are written to results/notes.md.
"""
from __future__ import annotations

import csv
import json
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.analysis import analyze
from app.core.graph import generate
from app.importers import parse_network_csv
from app.scenario import parse_scenario, network_from_generated

OUT = ROOT / "results"
METHODS = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]
METRICS = ["UTN", "UTP", "UTS", "MLU", "util_p95", "overloaded_links", "overloaded_flow_share", "hops", "stretch", "reach", "runtime"]
HEAD = ["experiment", "scenario", "network_type", "nodes", "seed", "repeats_requested", "repeats_used", "trust_model", "trust_parameter", "traffic", "lambda", "method", "P", *METRICS, *[m + "_ci" for m in METRICS]]
ROWS = []
NOTES = []


def generated(n=50, seed=1):
    net = generate("geo", n, seed)
    return {**network_from_generated(net), "generator": {"kind": "geo", "n": n, "seed": seed}}


def base(name, n=50, seed=1, methods=None, trust=None, traffic=None, repeats=30, params=None, whatif=None):
    return {
        "name": name, "network": generated(n, seed), "trust": trust or {"untrusted": []},
        "traffic": traffic or {"model": "uniform", "load": 0.7}, "methods": methods or METHODS,
        "reference": "M1", "params": params or {"penalty": 10, "beta": 2}, "repeats": repeats,
        "seed": seed, "vary_network": True, **({"whatif": whatif} if whatif else {}),
    }


def slug(s):
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in s)


def run(experiment, name, data, trust_label, trust_value):
    scn = parse_scenario(data)
    result = analyze(scn, with_insights=False)
    folder = OUT / experiment
    folder.mkdir(parents=True, exist_ok=True)
    stem = slug(name)
    (folder / f"{stem}.json").write_text(json.dumps(scn.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    per = []
    for method in result["selected"]:
        vals = result["methods"][method]["metrics"]
        row = {"experiment": experiment, "scenario": name, "network_type": "geo", "nodes": result["meta"]["n"],
               "seed": data["seed"], "repeats_requested": data["repeats"], "repeats_used": result["meta"]["repeats"],
               "trust_model": trust_label, "trust_parameter": trust_value, "traffic": data["traffic"]["model"],
               "lambda": data["traffic"]["load"], "method": method,
               "P": data["params"]["penalty"] if method == "M7" else ""}
        for metric in METRICS:
            row[metric] = vals[metric]["mean"]
            row[metric + "_ci"] = vals[metric]["ci"]
        ROWS.append(row); per.append(row)
    with (folder / f"{stem}.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=HEAD); w.writeheader(); w.writerows(per)
    if data["repeats"] != result["meta"]["repeats"]:
        NOTES.append(f"- {experiment}/{name}: запитано {data['repeats']} повторів, фактично {result['meta']['repeats']}; застосунок повторює серію лише за випадковою моделлю довіри.")
    return result


def svg_line(filename, title, series, y_label):
    w, h, left, bottom = 1100, 620, 100, 90
    xs = sorted({x for vals in series.values() for x, _ in vals}); ys = [y for vals in series.values() for _, y in vals]
    ymin, ymax = min(0, min(ys)), max(ys) or 1
    pad = (ymax - ymin) * .1 or 1; ymin -= pad; ymax += pad
    def X(x): return left + (w-left-40) * (x-xs[0]) / (xs[-1]-xs[0] or 1)
    def Y(y): return h-bottom - (h-bottom-60) * (y-ymin) / (ymax-ymin)
    colors = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c", "#0891b2", "#4f46e5", "#be123c"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><rect width="100%" height="100%" fill="white"/>',
           f'<text x="{w/2}" y="35" text-anchor="middle" font-size="22" font-family="Arial">{title}</text>',
           f'<line x1="{left}" y1="60" x2="{left}" y2="{h-bottom}" stroke="#222"/><line x1="{left}" y1="{h-bottom}" x2="{w-40}" y2="{h-bottom}" stroke="#222"/>',
           f'<text x="20" y="{h/2}" font-size="15" font-family="Arial" transform="rotate(-90 20 {h/2})">{y_label}</text>']
    for x in xs: out.append(f'<text x="{X(x):.0f}" y="{h-bottom+25}" text-anchor="middle" font-size="13" font-family="Arial">{x:g}</text>')
    for i, (label, vals) in enumerate(series.items()):
        color = colors[i % len(colors)]; pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in vals)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3"/>')
        out.append(f'<text x="{left+10+i*120}" y="{h-25}" fill="{color}" font-size="14" font-family="Arial">{label}</text>')
    out.append("</svg>"); (OUT / "figures" / filename).write_text("".join(out), encoding="utf-8")


def value(result, method, metric): return result["methods"][method]["metrics"][metric]["mean"]


def main():
    # Validation checks.
    run("checks", "check_1_M1_clean", base("check1", 30, methods=["M1"], repeats=1), "none", 0)
    run("checks", "check_2_M7_P0", base("check2", 30, methods=["M1", "M7"], repeats=1, params={"penalty": 0, "beta": 2}), "none", 0)
    run("checks", "check_3_M7_P100_M8", base("check3", 30, methods=["M7", "M8"], repeats=1, params={"penalty": 100, "beta": 2}), "none", 0)
    run("checks", "check_4_M6_random20", base("check4", 30, methods=["M6"], trust={"untrusted": [], "random_share": 20}, repeats=30), "random", 20)
    run("checks", "check_5_M5_lam01", base("check5", 30, methods=["M1", "M5"], traffic={"model": "uniform", "load": .1}, repeats=1), "none", 0)

    # E2: supplied figure-2 CSV.
    net = parse_network_csv((ROOT / "app/templates/paper_fig2.csv").read_bytes())
    for label, un in (("A_untrusted_E", [4]), ("B_untrusted_DEF", [3, 4, 5])):
        data = {"name": "E2 " + label, "network": {"nodes": net["nodes"], "edges": net["edges"]}, "trust": {"untrusted": un},
                "traffic": {"model": "uniform", "load": .7}, "methods": ["M1", "M6", "M7", "M8"], "reference": "M1",
                "params": {"penalty": 10, "beta": 2}, "repeats": 1, "seed": 1, "vary_network": False}
        run("E2", "E2_" + label, data, "manual", ",".join(map(str, un)))

    # E1 and figure 3.4.
    e1 = {}
    for lam in (.3, .5, .7, .9, 1.1):
        r = run("E1", f"E1_geo50_clean_lam{lam}", base("E1", methods=["M1","M2","M3","M4","M5"], traffic={"model":"uniform","load":lam}), "none", 0)
        for m in r["selected"]: e1.setdefault(m, []).append((lam, value(r, m, "MLU")))
    svg_line("figure_3_4_mlu_lambda.svg", "Рисунок 3.4 — Залежність MLU від рівня навантаження", e1, "MLU")

    # E3 random sweep for figure, plus zones and central nodes.
    e3 = {}
    for share in (5, 10, 15, 20, 25, 30):
        common = {"untrusted": [], "random_share": share}
        r = run("E3", f"E3_random{share}_base", base("E3", methods=["M1","M6","M8"], trust=common, traffic={"model":"uniform","load":.3}), "random", share)
        for p in (1, 10, 100):
            rp = run("E3", f"E3_random{share}_M7_P{p}", base("E3", methods=["M7"], trust=common, traffic={"model":"uniform","load":.3}, params={"penalty":p,"beta":2}), "random", share)
            if share == 20: e3.setdefault(f"M7 P={p}", []).append((share, value(rp,"M7","UTN")))
        for m in r["selected"]: e3.setdefault(m, []).append((share, value(r,m,"UTN")))
    for radius in (1,2,3):
        trust={"untrusted": [], "random_zone": radius}
        run("E3", f"E3_zoneR{radius}_base", base("E3", methods=["M1","M6","M8"], trust=trust, traffic={"model":"uniform","load":.3}), "zone", radius)
        for p in (1,10,100): run("E3", f"E3_zoneR{radius}_M7_P{p}", base("E3", methods=["M7"], trust=trust, traffic={"model":"uniform","load":.3}, params={"penalty":p,"beta":2}), "zone", radius)
    # Deterministic central 10% via the dashboard's implementation is not exposed to the core; record it.
    NOTES.append("- E3: серію «найвпливовіші 10%» не автоматизовано, бо це інструмент інтерфейсу, а не поле сценарію API; її потрібно виконати в дашборді вручну.")
    svg_line("figure_3_5_utn_trust.svg", "Рисунок 3.5 — UTN залежно від частки недовірених вузлів", e3, "UTN")

    # E4.
    for lam in (.5,.9,1.1): run("E4", f"E4_hotspot_lam{lam}", base("E4", methods=["M1","M2","M3","M4","M5"], traffic={"model":"hotspot","hotspot":0,"hotspot_share":50,"load":lam}), "none", 0)

    # E5 and figure 3.6, using the requested representative λ=.9 points.
    scatter = {}
    for tm, trust, tval in (("random20", {"untrusted":[],"random_share":20},20), ("zoneR2", {"untrusted":[],"random_zone":2},2)):
        for traffic in ("uniform","hotspot"):
            for lam in (.5,.9,1.1):
                tr={"model":traffic,"load":lam};
                if traffic=="hotspot": tr.update({"hotspot":0,"hotspot_share":50})
                r=run("E5", f"E5_{tm}_{traffic}_lam{lam}_base", base("E5", methods=["M1","M4","M5","M6","M8"], trust=trust, traffic=tr), tm, tval)
                r7=run("E5", f"E5_{tm}_{traffic}_lam{lam}_M7P10", base("E5", methods=["M7"], trust=trust, traffic=tr, params={"penalty":10,"beta":2}), tm, tval)
                if tm=="random20" and traffic=="hotspot" and lam==.9:
                    for m in r["selected"]: scatter[m]=[(value(r,m,"MLU"),value(r,m,"UTS"))]
                    scatter["M7"]=[(value(r7,"M7","MLU"),value(r7,"M7","UTS"))]
    svg_line("figure_3_6_uts_mlu.svg", "Рисунок 3.6 — UTS проти MLU (Random 20%, hotspot, λ=0.9)", scatter, "UTS")

    # E6.
    timing={}
    for n in (20,50,100,200):
        r=run("E6", f"E6_geo{n}_random20", base("E6", n=n, methods=METHODS, trust={"untrusted":[],"random_share":20}, traffic={"model":"uniform","load":.7}, repeats=10), "random",20)
        for m in r["selected"]: timing.setdefault(m, []).append((n,value(r,m,"runtime")))
    svg_line("figure_3_7_runtime_size.svg", "Рисунок 3.7 — Час розрахунку залежно від кількості вузлів", timing, "Час, мс")

    # E7: a random-zone change is supplied as what-if nodes from a deterministic zone sample.
    from app.core.trust import random_zone
    net50 = generate("geo",50,1); zone_ids = random_zone(net50,2,1)
    run("E7", "E7_zone_change", base("E7", methods=["M1","M6","M7","M8"], trust={"untrusted":[]}, traffic={"model":"uniform","load":.7}, params={"penalty":10,"beta":2}, whatif={"untrusted":zone_ids}), "whatif_zone",2)

    with (OUT / "results.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=HEAD); w.writeheader(); w.writerows(ROWS)
    NOTES.insert(0, "# Нотатки до автоматизованого прогону\n\nУсі числові результати одержані ядром застосунку, без ручного редагування.")
    (OUT / "notes.md").write_text("\n".join(NOTES)+"\n",encoding="utf-8")
    print(f"Готово: {len(ROWS)} рядків у {OUT/'results.csv'}")


if __name__ == "__main__": main()
