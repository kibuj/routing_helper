"""Режим «Що, якщо»: як зміняться таблиці маршрутизації, якщо вузли стануть недовіреними."""
from __future__ import annotations

from . import analysis
from .core import metrics as mx
from .core.routing import TRUST_AWARE, route
from .core.traffic import scale_flows
from .scenario import Scenario, materialize, require_valid


def whatif(scn: Scenario, nodes: list[int], top: int = 10):
    require_valid(scn)
    inst = materialize(scn, 0)
    net, ids = inst.net, inst.ids
    idx = {v: i for i, v in enumerate(ids)}
    extra = {idx[u] for u in nodes if u in idx}
    if not extra:
        raise ValueError("Оберіть хоча б один вузол")
    params = scn.params.model_dump()
    base = route("M1", net, inst.flows, inst.untrusted, params)
    if scn.traffic.absolute:
        k = 1.0
    else:
        _, k = scale_flows([], mx.raw_max_rho(net, base), scn.traffic.load, False)
    flows = [(s, t, v * k) for s, t, v in inst.flows]
    un_after = inst.untrusted | extra
    out = {}
    for m in analysis.selected_methods(scn):
        b = route(m, net, flows, inst.untrusted, params)
        a = route(m, net, flows, un_after, params) if m in TRUST_AWARE else b
        changed, total, keys = mx.table_diff(b.table, a.table)
        mb, ma = mx.evaluate(net, b, inst.untrusted), mx.evaluate(net, a, un_after)
        mb_u = mx.evaluate(net, b, un_after)  # старі маршрути за нової довіри
        old = {(f.s, f.t): f for f in b.routes}
        new = {(f.s, f.t): f for f in a.routes}
        rows = []
        for (s, t) in keys:
            fo, fn = old.get((s, t)), new.get((s, t))
            if fo is None and fn is None:
                continue
            ho = fo.hops() if fo else None
            hn = fn.hops() if fn else None
            rows.append({
                "src": ids[s], "dst": ids[t], "src_label": net.labels[s], "dst_label": net.labels[t],
                "old": [net.labels[u] for u in fo.path_nodes()] if fo and fo.single else None,
                "new": [net.labels[u] for u in fn.path_nodes()] if fn and fn.single else None,
                "old_next": [net.labels[v] for v in b.table[(s, t)]],
                "new_next": [net.labels[v] for v in a.table[(s, t)]],
                "d_hops": (hn - ho) if ho is not None and hn is not None else None,
                "vol": (fo or fn).vol,
            })
        rows.sort(key=lambda r: (-(abs(r["d_hops"]) if r["d_hops"] is not None else 99), -r["vol"], r["src"], r["dst"]))
        out[m] = {
            "changed": changed, "total": total, "changed_share": changed / total if total else 0.0,
            "trust_aware": m in TRUST_AWARE,
            "before": {x: mb[x] for x in ("UTN", "UTS", "hops", "reach")},
            "after": {x: ma[x] for x in ("UTN", "UTS", "hops", "reach")},
            "old_routes_under_new_trust": {x: mb_u[x] for x in ("UTN", "UTS")},
            "top_changes": rows[:top],
        }
    return {"nodes": sorted(nodes), "methods": out}
