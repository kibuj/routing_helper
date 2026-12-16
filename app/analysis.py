"""Головний розрахунок: сценарій → показники, критерії, оцінки, довірчі інтервали, висновки."""
from __future__ import annotations

import math
from collections import OrderedDict
from typing import Callable, Optional

from .core import scoring
from .core import metrics as mx
from .core.routing import TRUST_AWARE, route, routing_table
from .core.traffic import scale_flows
from .scenario import Scenario, has_random, materialize, require_valid

T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
       10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
       18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
       26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042}
METRIC_KEYS = ["UTN", "UTP", "UTS", "hops", "stretch", "delay", "MLU", "util_avg", "util_p95",
               "overloaded_links", "overloaded_flow_share", "reach", "unreachable", "runtime"]


def tcrit(df: int) -> float:
    if df <= 0:
        return 0.0
    return T95.get(df, 1.98 if df <= 120 else 1.96)


def stat(values):
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return {"mean": mean, "ci": 0.0}
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    return {"mean": mean, "ci": tcrit(n - 1) * sd / math.sqrt(n)}


_M5_CACHE: "OrderedDict" = OrderedDict()
_M5_CACHE_SIZE = 6


def route_cached(method, net, flows, untrusted, params):
    """M5 — найповільніший метод і не залежить від довіри, тому його маршрути кешуються
    за ключем (мережа, потоки, β): у графіках залежності від частки недовірених чи штрафу P він рахується один раз."""
    if method != "M5":
        return route(method, net, flows, untrusted, params)
    key = (net.n, tuple(net.edges), tuple(flows), params.get("beta"))
    hit = _M5_CACHE.get(key)
    if hit is not None:
        _M5_CACHE.move_to_end(key)
        return hit
    r = route(method, net, flows, untrusted, params)
    _M5_CACHE[key] = r
    while len(_M5_CACHE) > _M5_CACHE_SIZE:
        _M5_CACHE.popitem(last=False)
    return r


def selected_methods(scn: Scenario):
    return list(dict.fromkeys(scn.methods))


def needed_methods(scn: Scenario):
    return list(dict.fromkeys(scn.methods + [scn.reference, "M1"]))


def run_repeat(scn: Scenario, rep: int):
    inst = materialize(scn, rep)
    net, un = inst.net, inst.untrusted
    params = scn.params.model_dump()
    base = route("M1", net, inst.flows, un, params)
    if scn.traffic.absolute:
        k = 1.0
    else:
        _, k = scale_flows([], mx.raw_max_rho(net, base), scn.traffic.load, False)
    for fr in base.routes:  # масштабуємо обсяги на місці — M1 не потрібно рахувати вдруге
        fr.vol *= k
    base.unreachable = [(s, t, v * k) for s, t, v in base.unreachable]
    flows = [(s, t, v * k) for s, t, v in inst.flows]
    out = {}
    for m in needed_methods(scn):
        r = base if m == "M1" else route_cached(m, net, flows, un, params)
        out[m] = {"metrics": mx.evaluate(net, r, un), "table": r.table}
    h_base = out["M1"]["metrics"]["hops"]
    for m in out:
        out[m]["metrics"]["stretch"] = out[m]["metrics"]["hops"] / h_base if h_base else 1.0
    extra = set()
    if scn.whatif:
        idx = {v: i for i, v in enumerate(inst.ids)}
        extra = {idx[u] for u in scn.whatif.untrusted if u in idx}
    weights = scn.weights.model_dump()
    for m, d in out.items():
        stab = None
        d["stab_changed"] = 0
        if scn.whatif:
            after = routing_table(m, net, un | extra, params) if m in TRUST_AWARE else d["table"]
            changed, total, _ = mx.table_diff(d["table"], after)
            d["stab_changed"] = changed
            stab = 100.0 * (1 - changed / total) if total else 100.0
        d["crit"] = scoring.criteria(d["metrics"], h_base, stab)
        d["score"] = scoring.overall(d["crit"], weights)
        d.pop("table")
        d["metrics"].pop("_rho", None)
    return out, {"untrusted": sorted(inst.ids[i] for i in un), "n": net.n, "edges": len(net.edges),
                 "flows": len(inst.flows)}


def _significant(diffs, ref_scores):
    s = stat(diffs)
    if len(diffs) > 1:
        return abs(s["mean"]) > s["ci"] if s["ci"] > 0 else abs(s["mean"]) >= 0.5
    ref_mean = sum(ref_scores) / len(ref_scores)
    base = ref_mean if ref_mean > 0 else 100.0
    return abs(s["mean"]) / base >= 0.02


def aggregate(scn: Scenario, reps, metas):
    sel = selected_methods(scn)
    methods = list(dict.fromkeys(sel + [scn.reference]))
    weights = scn.weights.model_dump()
    res = {}
    ref_scores = [r[scn.reference]["score"] for r in reps]
    for m in methods:
        metrics = {k: stat([r[m]["metrics"][k] for r in reps]) for k in METRIC_KEYS}
        crit = {k: stat([r[m]["crit"][k] for r in reps]) for k in reps[0][m]["crit"]}
        score = stat([r[m]["score"] for r in reps])
        diffs = [r[m]["score"] - r[scn.reference]["score"] for r in reps]
        cdiff = {k: sum(r[m]["crit"][k] - r[scn.reference]["crit"][k] for r in reps) / len(reps)
                 for k in crit}
        g = scoring.grade(score["mean"])
        res[m] = {
            "metrics": metrics, "criteria": crit, "score": score, "grade": g,
            "grade_label": scoring.grade_word(g),
            "delta": {**stat(diffs), "significant": bool(m != scn.reference and _significant(diffs, ref_scores)),
                      "criteria": cdiff},
            "breakdown": scoring.breakdown({k: v["mean"] for k, v in crit.items()}, weights),
            "stab_changed": sum(r[m]["stab_changed"] for r in reps) / len(reps),
        }
    ranked = sorted(sel, key=lambda m: (-res[m]["score"]["mean"], sel.index(m)))
    avg = sum(res[m]["score"]["mean"] for m in sel) / len(sel)
    axes = list(res[ranked[0]]["criteria"].keys())
    return {
        "selected": sel, "reference": scn.reference, "ranked": ranked,
        "methods": res,
        "markers": {"reference": res[scn.reference]["score"]["mean"], "average": avg},
        "radar": {"axes": [{"key": a, "label": scoring.CRITERIA_UA[a]} for a in axes],
                  "series": {m: [res[m]["criteria"][a]["mean"] for a in axes] for m in sel}},
        "meta": {**metas[0], "repeats": len(reps), "random": has_random(scn), "load": scn.traffic.load,
                 "absolute": scn.traffic.absolute, "whatif": bool(scn.whatif),
                 "network_generated": bool(scn.network.generator),
                 "untrusted_mean": sum(len(m["untrusted"]) for m in metas) / len(metas)},
        "weights": weights,
    }


def analyze(scn: Scenario, progress: Optional[Callable[[int, int], None]] = None, with_insights=True):
    require_valid(scn)
    n_rep = scn.repeats if has_random(scn) else 1
    reps, metas = [], []
    for i in range(n_rep):
        r, meta = run_repeat(scn, i)
        reps.append(r)
        metas.append(meta)
        if progress:
            progress(i + 1, n_rep)
    result = aggregate(scn, reps, metas)
    if with_insights:
        from .insights import build_insights
        result["insights"] = build_insights(result, scn)
    return result
