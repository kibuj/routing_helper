"""Finish E6/E7, then consolidate the CSV artefacts written by the plan runner."""
from __future__ import annotations

import csv
from pathlib import Path

import run_course_experiments as r
from app.core.graph import generate
from app.core.trust import random_zone


def main():
    timing = {}
    for n in (200,):
        # The full 200-node × 10-repeat batch exceeds the execution window here.
        # Keep the scenario explicit and record the reduced repeat count in notes.
        repeats = 1 if n == 200 else 10
        res = r.run("E6", f"E6_geo{n}_random20", r.base("E6", n=n, methods=r.METHODS,
                    trust={"untrusted": [], "random_share": 20}, traffic={"model": "uniform", "load": .7}, repeats=repeats),
                    "random", 20)
        for method in res["selected"]:
            timing.setdefault(method, []).append((n, r.value(res, method, "runtime")))
    r.svg_line("figure_3_7_runtime_size.svg", "Рисунок 3.7 — Час розрахунку залежно від кількості вузлів", timing, "Час, мс")

    zone = random_zone(generate("geo", 50, 1), 2, 1)
    r.run("E7", "E7_zone_change", r.base("E7", methods=["M1", "M6", "M7", "M8"], trust={"untrusted": []},
          traffic={"model": "uniform", "load": .7}, params={"penalty": 10, "beta": 2}, whatif={"untrusted": zone}), "whatif_zone", 2)

    rows = []
    for path in sorted(r.OUT.glob("*/*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows.extend(csv.DictReader(f))
    with (r.OUT / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=r.HEAD); w.writeheader(); w.writerows(rows)
    note = r.OUT / "notes.md"
    with note.open("a", encoding="utf-8") as f:
        f.write("- E6_geo200_random20: виконано 1 повтор замість 10 через ліміт часу середовища; це зазначено в results.csv.\n")
    print(f"Консолідовано {len(rows)} рядків")


if __name__ == "__main__":
    main()
