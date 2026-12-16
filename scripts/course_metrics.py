from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = list(csv.DictReader((ROOT / "agent_handoff" / "results.csv").open(encoding="utf-8-sig")))

def f(x):
    return float(x) if x not in (None, "") else None

def pick(exp, contains, methods=None):
    result = [r for r in ROWS if r["experiment"] == exp and all(s in r["scenario"] for s in contains)]
    if methods:
        result = [r for r in result if r["method"] in methods]
    return result

out = {}
out["e1"] = sorted(pick("E1", ["lam0.7"]), key=lambda r: r["method"])
out["e3_random"] = []
for share in (10, 20, 30):
    rows = pick("E3", [f"random{share}_base"]) + pick("E3", [f"random{share}_M7_P10"])
    out["e3_random"].extend(sorted(rows, key=lambda r: r["method"]))
out["e5"] = sorted(pick("E5", ["random20_hotspot_lam0.9"]), key=lambda r: r["method"])
out["e6"] = sorted(pick("E6", ["geo"]), key=lambda r: (int(r["nodes"]), r["method"]))
out["e7"] = pick("E7", ["zone_change"])

with (ROOT / "tmp_course_metrics.json").open("w", encoding="utf-8") as stream:
    json.dump(out, stream, ensure_ascii=False, indent=2)
