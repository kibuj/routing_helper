"""Маршрути від вибраного кореня: дерево шляхів, статус довіри, завантаження каналів, різниця з еталоном."""
from __future__ import annotations

from . import analysis
from .core import metrics as mx
from .core.routing import route
from .core.traffic import scale_flows
from .scenario import Scenario, materialize, require_valid


def _tree(net, un, method, root, params):
    flows = [(root, t, 1.0) for t in range(net.n) if t != root]
    r = route(method, net, flows, un, params)
    edges = {}
    for fr in r.routes:
        flagged = {}
        for u in fr.order:
            flagged.setdefault(u, False)
            for v, e in fr.succ.get(u, ()):
                red = flagged[u] or (u != root and u in un)
                flagged[v] = flagged.get(v, False) or red
                edges[e] = edges.get(e, False) or red
    return edges, r


def _paths(net, r):
    rows = [{"dst": net.labels[f.t], "t": f.t, "hops": f.hops(), "path": [net.labels[u] for u in f.order] if f.single else None}
            for f in r.routes]
    rows += [{"dst": net.labels[t], "t": t, "hops": None, "path": None} for _, t, _v in r.unreachable]
    return sorted(rows, key=lambda x: x["t"])


def routes_view(scn: Scenario, method: str, root: int, compare: bool = False):
    require_valid(scn)
    if method not in analysis.needed_methods(scn) and method not in scn.methods:
        pass
    inst = materialize(scn, 0)
    net, un, ids = inst.net, inst.untrusted, inst.ids
    idx = {v: i for i, v in enumerate(ids)}
    if root not in idx:
        raise ValueError("Кореня немає в мережі")
    params = scn.params.model_dump()
    base = route("M1", net, inst.flows, un, params)
    k = 1.0 if scn.traffic.absolute else scale_flows([], mx.raw_max_rho(net, base), scn.traffic.load, False)[1]
    flows = [(s, t, v * k) for s, t, v in inst.flows]
    met = mx.evaluate(net, route(method, net, flows, un, params), un)
    rho = met["_rho"]
    tree, troute = _tree(net, un, method, idx[root], params)
    ref_tree, rroute = _tree(net, un, scn.reference, idx[root], params) if compare and scn.reference != method else ({}, None)
    out = []
    for i, e in enumerate(net.edges):
        status = "unused"
        if i in tree:
            status = "after_untrusted" if tree[i] else "trusted"
        change = None
        if compare and ref_tree is not None and scn.reference != method:
            if i in tree and i not in ref_tree:
                change = "added"
            elif i in ref_tree and i not in tree:
                change = "removed"
        out.append({"id": i, "a": ids[e.a], "b": ids[e.b], "rho": rho[i], "status": status, "change": change})
    return {"method": method, "reference": scn.reference, "root": root, "edges": out,
            "untrusted": sorted(ids[u] for u in un),
            "paths": _paths(net, troute), "ref_paths": _paths(net, rroute) if rroute else None}
