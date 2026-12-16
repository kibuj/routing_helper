"""Показники методу за маршрутами потоків."""
from __future__ import annotations

import math

from .graph import Network
from .routing import Routing


def percentile(values, q):
    if not values:
        return 0.0
    xs = sorted(values)
    k = max(0, min(len(xs) - 1, math.ceil(q * len(xs)) - 1))
    return xs[k]


def evaluate(net: Network, r: Routing, untrusted: set) -> dict:
    un = lambda u: u in untrusted
    total_flows = len(r.routes) + len(r.unreachable)
    loads = [0.0] * len(net.edges)
    hops = delay = utn = utp = 0.0
    vol_sum = uts_vol = 0.0
    for fr in r.routes:
        _, ef = fr.walk()
        h = d = 0.0
        for e, f in ef.items():
            loads[e] += fr.vol * f
            h += f
            d += f * net.edges[e].delay
        hops += h
        delay += d
        utn += fr.expected_nodes(un)
        hit = fr.hit_node(un)
        utp += hit
        vol_sum += fr.vol
        uts_vol += fr.vol * hit
    k = len(r.routes) or 1
    rho = [loads[i] / e.cap for i, e in enumerate(net.edges)]
    over = {i for i, x in enumerate(rho) if x > 1 + 1e-9}
    over_vol = sum(fr.vol * fr.hit_edge(over.__contains__) for fr in r.routes) if over else 0.0
    return {
        "UTN": utn / k,
        "UTP": utp / k,
        "UTS": uts_vol / vol_sum if vol_sum else 0.0,
        "hops": hops / k,
        "delay": delay / k,
        "MLU": max(rho) if rho else 0.0,
        "util_avg": sum(rho) / len(rho) if rho else 0.0,
        "util_p95": percentile(rho, 0.95),
        "overloaded_links": float(len(over)),
        "overloaded_flow_share": over_vol / vol_sum if vol_sum else 0.0,
        "reach": len(r.routes) / total_flows if total_flows else 1.0,
        "unreachable": float(len(r.unreachable)),
        "runtime": r.runtime_ms,
        "_rho": rho,
    }


def raw_max_rho(net: Network, r: Routing) -> float:
    loads = [0.0] * len(net.edges)
    for fr in r.routes:
        for e, f in fr.walk()[1].items():
            loads[e] += fr.vol * f
    return max((loads[i] / e.cap for i, e in enumerate(net.edges)), default=0.0)


def table_diff(before: dict, after: dict):
    changed = [k for k in before if before[k] != after.get(k)]
    return len(changed), len(before), changed
