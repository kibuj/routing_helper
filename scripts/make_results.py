"""Збирає results.csv з файлів, які експортує програма.

Для кожного запуску потрібна пара файлів з однаковою назвою в одній папці:
    E3_geo50_random20_lam0.3.json   (кнопка «JSON сценарію»)
    E3_geo50_random20_lam0.3.csv    (кнопка «CSV» у таблиці порівняння)
Необов'язково поруч скріншот E3_geo50_random20_lam0.3.png — його ім'я потрапить у колонку screenshot_file.

Запуск (з кореня проєкту):
    python scripts/make_results.py results            # шукає *.json у results/ і підпапках
    python scripts/make_results.py results -o results/results.csv
Рядок — «запуск × метод». Додано колонки *_ci (півширина 95% довірчого інтервалу).
"""
import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

COLUMNS = ["experiment", "run_date", "network_type", "nodes", "seed", "repeats", "trust_model", "untrusted_share_or_zone",
           "traffic_model", "lambda", "method", "P", "beta", "UTN", "UTP_pct", "UTS_pct", "reach_pct", "hops_avg", "stretch",
           "MLU", "util_p95", "overloaded_links", "overloaded_flow_share_pct", "runtime_ms", "score", "grade",
           "scenario_file", "screenshot_file", "notes"]
METRIC = {  # рядок CSV таблиці -> колонка results.csv
    "Недовірені транзитні вузли на шляху": "UTN", "Шляхи з недовіреним транзитом, %": "UTP_pct",
    "Трафік через недовірені вузли, %": "UTS_pct", "Досяжність, %": "reach_pct", "Середня довжина шляху, хопів": "hops_avg",
    "Подовження шляху": "stretch", "Максимальне завантаження (MLU)": "MLU", "Завантаження, 95-й перцентиль": "util_p95",
    "Перевантажених каналів": "overloaded_links", "Потоків через перевантажені канали, %": "overloaded_flow_share_pct",
    "Час розрахунку, мс": "runtime_ms", "Загальна оцінка": "score"}
NUMERIC = [c for c in METRIC.values()]


def grade(s):
    return "A+" if s >= 100 else "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 70 else "D" if s >= 60 else "F"


def trust_info(scn, stem):
    t = scn["trust"]
    if t.get("random_share") is not None:
        return "random", t["random_share"]
    if t.get("random_zone") is not None:
        return "zone", t["random_zone"]
    n = len(t.get("untrusted") or [])
    if n == 0:
        return "none", 0
    return ("central" if "central" in stem.lower() else "manual"), f"{n} вузлів"


def read_table(path):
    rows = list(csv.reader(path.read_text(encoding="utf-8-sig").splitlines()))
    methods = [h for h in rows[0][1:] if "±" not in h]
    out = {m: {} for m in methods}
    for r in rows[1:]:
        col = METRIC.get(r[0])
        if not col:
            continue
        for i, m in enumerate(methods):
            out[m][col] = r[1 + 2 * i]
            out[m][col + "_ci"] = r[2 + 2 * i]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args()
    root = Path(a.folder)
    out = Path(a.out) if a.out else root / "results.csv"
    header = COLUMNS + [c + "_ci" for c in NUMERIC]
    rows, missing = [], []
    for js in sorted(root.rglob("*.json")):
        tb = js.with_suffix(".csv")
        if js.name.startswith("results") or not tb.exists():
            if not js.name.startswith("results"):
                missing.append(js.name)
            continue
        scn = json.loads(js.read_text(encoding="utf-8"))
        if "network" not in scn:
            continue
        gen = scn["network"].get("generator")
        tm, share = trust_info(scn, js.stem)
        random_on = scn["trust"].get("random_share") is not None or scn["trust"].get("random_zone") is not None
        traffic = scn["traffic"]
        tmodel = traffic["model"] + (f"_{traffic['hotspot_share']:g}pct" if traffic["model"] == "hotspot" else "")
        shot = next((p.name for p in (js.with_suffix(".png"), js.with_suffix(".jpg")) if p.exists()), "")
        for m, vals in read_table(tb).items():
            row = {"experiment": js.stem.split("_")[0], "run_date": dt.date.fromtimestamp(js.stat().st_mtime).isoformat(),
                   "network_type": gen["kind"] if gen else "custom", "nodes": len(scn["network"]["nodes"]), "seed": scn["seed"],
                   "repeats": scn["repeats"] if random_on else 1, "trust_model": tm, "untrusted_share_or_zone": share,
                   "traffic_model": tmodel, "lambda": traffic["load"], "method": m,
                   "P": scn["params"]["penalty"] if m == "M7" else "", "beta": scn["params"]["beta"] if m == "M5" else "",
                   "scenario_file": js.name, "screenshot_file": shot, "notes": "", **vals}
            if row.get("score") not in (None, ""):
                row["grade"] = grade(float(row["score"]))
            rows.append(row)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"Записано {len(rows)} рядків у {out}")
    if missing:
        print("Немає пари .csv для:", ", ".join(missing), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
