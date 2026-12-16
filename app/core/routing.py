"""Методи маршрутизації M1–M8.

Кожен метод повертає Routing: маршрути потоків (FlowRoute), список недосяжних потоків
і таблицю маршрутизації «наступні вузли» для всіх пар (потрібна для оцінки стабільності).
Маршрут — DAG із рівним розподілом на кожному вузлі: для одношляхових методів це ланцюжок,
для ECMP (M4) — усі найкоротші шляхи за хопами.
"""
from __future__ import annotations

import heapq
import math
import time
from collections import defaultdict
from dataclasses import dataclass, field

from .graph import Network

INF = math.inf
METHODS = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]
TRUST_AWARE = {"M6", "M7", "M8"}
LOAD_AWARE = {"M5"}
EPS = 1e-12


class FlowRoute:
    __slots__ = ("s", "t", "vol", "order", "succ", "single", "_mass", "_ef")

    def __init__(self, s, t, vol, order, succ, single):
        self.s, self.t, self.vol = s, t, vol
        self.order, self.succ, self.single = order, succ, single
        self._mass = None
        self._ef = None

    @classmethod
    def chain(cls, s, t, vol, nodes, edges):
        succ = {nodes[i]: [(nodes[i + 1], edges[i])] for i in range(len(edges))}
        return cls(s, t, vol, nodes, succ, True)

    def walk(self):
        """(імовірність проходження вузла, частка потоку на каналі)."""
        if self._mass is None:
            mass = {self.s: 1.0}
            ef = {}
            for u in self.order:
                nx = self.succ.get(u)
                if not nx:
                    continue
                share = mass.get(u, 0.0) / len(nx)
                for v, e in nx:
                    mass[v] = mass.get(v, 0.0) + share
                    ef[e] = ef.get(e, 0.0) + share
            self._mass, self._ef = mass, ef
        return self._mass, self._ef

    def hops(self):
        return sum(self.walk()[1].values())

    def path_nodes(self):
        """Для одношляхових маршрутів — послідовність вузлів."""
        return list(self.order) if self.single else None

    def _hit(self, node_pred=None, edge_pred=None):
        """Імовірність, що маршрут містить проміжний вузол/канал, який задовольняє умову."""
        if self.single:
            if node_pred and any(node_pred(u) for u in self.order[1:-1]):
                return 1.0
            if edge_pred and any(edge_pred(self.succ[u][0][1]) for u in self.order[:-1]):
                return 1.0
            return 0.0
        flag = {self.s: (1.0, 0.0)}
        for u in self.order:
            nx = self.succ.get(u)
            if not nx:
                continue
            a, b = flag.get(u, (0.0, 0.0))
            sa, sb = a / len(nx), b / len(nx)
            for v, e in nx:
                na, nb = flag.get(v, (0.0, 0.0))
                hit = (edge_pred is not None and edge_pred(e)) or (
                    node_pred is not None and v != self.t and node_pred(v))
                flag[v] = (na, nb + sa + sb) if hit else (na + sa, nb + sb)
        return flag.get(self.t, (0.0, 0.0))[1]

    def hit_node(self, pred):
        return self._hit(node_pred=pred)

    def hit_edge(self, pred):
        return self._hit(edge_pred=pred)

    def expected_nodes(self, pred):
        mass = self.walk()[0]
        return sum(m for u, m in mass.items() if u != self.s and u != self.t and pred(u))


@dataclass
class Routing:
    routes: list = field(default_factory=list)
    unreachable: list = field(default_factory=list)  # [(s, t, vol)]
    table: dict = field(default_factory=dict)  # (s, t) -> tuple наступних вузлів
    runtime_ms: float = 0.0


def dijkstra(net: Network, s, w, block=None, target=None):
    n = net.n
    dist = [INF] * n
    prev = [-1] * n
    preve = [-1] * n
    dist[s] = 0.0
    heap = [(0.0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        if u == target:
            break
        if block is not None and u != s and block[u]:
            continue
        for v, e in net.adj[u]:
            nd = d + w(e, v)
            if nd < dist[v] - EPS:
                dist[v] = nd
                prev[v] = u
                preve[v] = e
                heapq.heappush(heap, (nd, v))
    return dist, prev, preve


def _path(prev, preve, s, t):
    nodes, edges = [t], []
    x = t
    while x != s:
        edges.append(preve[x])
        x = prev[x]
        nodes.append(x)
    nodes.reverse()
    edges.reverse()
    return nodes, edges


def _first_hops(dist, prev, s, n):
    first = [None] * n
    for v in sorted((i for i in range(n) if dist[i] < INF and i != s), key=lambda i: (dist[i], i)):
        first[v] = v if prev[v] == s else first[prev[v]]
    return first


def _weight_fn(method, net, untrusted, params, loads=None):
    un = [i in untrusted for i in range(net.n)]
    m_edges = max(1, len(net.edges))
    cref = params.get("cref") or max(e.cap for e in net.edges)
    if method == "M2":
        wa = [e.delay for e in net.edges]
        return lambda e, v: wa[e], un
    if method == "M3":
        wa = [max(1.0, cref / e.cap) for e in net.edges]
        return lambda e, v: wa[e], un
    if method == "M7":
        p = float(params.get("penalty", 10))
        return lambda e, v: 1.0 + (p if un[v] else 0.0), un
    if method == "M8":
        wa = []
        for e in net.edges:
            k = int(un[e.a]) + int(un[e.b])
            wa.append(1.0 if k == 0 else float(k * m_edges))
        return lambda e, v: wa[e], un
    if method == "M5":
        beta = float(params.get("beta", 2))
        caps = [e.cap for e in net.edges]

        def w(e, v):
            rho = min(0.99, loads[e] / caps[e])
            return 1.0 + beta * (1.0 / (1.0 - rho) - 1.0)
        return w, un
    return (lambda e, v: 1.0), un  # M1, M6


def _spt_routing(method, net, flows, untrusted, params):
    t0 = time.perf_counter()
    w, un = _weight_fn(method, net, untrusted, params)
    block = un if method == "M6" else None
    by_src = defaultdict(list)
    for s, t, vol in flows:
        by_src[s].append((t, vol))
    r = Routing()
    for s in range(net.n):
        dist, prev, preve = dijkstra(net, s, w, block)
        first = _first_hops(dist, prev, s, net.n)
        for t in range(net.n):
            if t != s:
                r.table[(s, t)] = (first[t],) if first[t] is not None else ()
        for t, vol in by_src.get(s, ()):
            if dist[t] == INF:
                r.unreachable.append((s, t, vol))
            else:
                nodes, edges = _path(prev, preve, s, t)
                r.routes.append(FlowRoute.chain(s, t, vol, nodes, edges))
    r.runtime_ms = (time.perf_counter() - t0) * 1000
    return r


def _ecmp_routing(net, flows):
    t0 = time.perf_counter()
    d = [net.bfs_dist(i) for i in range(net.n)]
    r = Routing()
    for s in range(net.n):
        for t in range(net.n):
            if t != s:
                r.table[(s, t)] = tuple(sorted(v for v, _ in net.adj[s] if d[v][t] == d[s][t] - 1)) \
                    if d[s][t] < INF else ()
    for s, t, vol in flows:
        if d[s][t] == INF:
            r.unreachable.append((s, t, vol))
            continue
        succ, order = {}, []
        frontier = [s]
        seen = {s}
        while frontier:
            nxt = []
            for u in frontier:
                order.append(u)
                if u == t:
                    continue
                lst = [(v, e) for v, e in net.adj[u] if d[v][t] == d[u][t] - 1]
                succ[u] = lst
                for v, _ in lst:
                    if v not in seen:
                        seen.add(v)
                        nxt.append(v)
            frontier = nxt
        r.routes.append(FlowRoute(s, t, vol, order, succ, False))
    r.runtime_ms = (time.perf_counter() - t0) * 1000
    return r


def _load_aware_routing(net, flows, untrusted, params):
    """M5: потоки розміщуються по черзі (спершу найбільші); вага каналу зростає з його завантаженням.

    У великих мережах (понад ~1500 потоків) вага оновлюється не після кожного потоку,
    а раз на пакет потоків — так розрахунок лишається швидким."""
    t0 = time.perf_counter()
    snap = [0.0] * len(net.edges)  # завантаження, яке бачить Дейкстра
    true = [0.0] * len(net.edges)
    w, un = _weight_fn("M5", net, untrusted, params, snap)
    ordered = sorted(flows, key=lambda f: (-f[2], f[0], f[1]))
    batch = max(1, math.ceil(len(ordered) / 1500))
    r = Routing()
    for i, (s, t, vol) in enumerate(ordered):
        dist, prev, preve = dijkstra(net, s, w, None, target=t)
        if dist[t] == INF:
            r.unreachable.append((s, t, vol))
        else:
            nodes, edges = _path(prev, preve, s, t)
            r.routes.append(FlowRoute.chain(s, t, vol, nodes, edges))
            for e in edges:
                true[e] += vol
        if (i + 1) % batch == 0:
            snap[:] = true
    snap[:] = true
    for s in range(net.n):
        dist, prev, _ = dijkstra(net, s, w)
        first = _first_hops(dist, prev, s, net.n)
        for t in range(net.n):
            if t != s:
                r.table[(s, t)] = (first[t],) if first[t] is not None else ()
    r.runtime_ms = (time.perf_counter() - t0) * 1000
    return r


def route(method: str, net: Network, flows, untrusted, params=None) -> Routing:
    params = params or {}
    if method not in METHODS:
        raise ValueError(f"Невідомий метод {method}")
    if method == "M4":
        return _ecmp_routing(net, flows)
    if method == "M5":
        return _load_aware_routing(net, flows, untrusted, params)
    return _spt_routing(method, net, flows, untrusted, params)


def routing_table(method, net, untrusted, params=None):
    """Лише таблиця маршрутизації (без потоків) — для оцінки стабільності."""
    return route(method, net, [], untrusted, params).table


def path_from_table_free(method, net, s, t, untrusted, params=None):
    """Один шлях s→t (для візуалізації) без урахування навантаження."""
    r = route(method, net, [(s, t, 1.0)], untrusted, params)
    return r.routes[0] if r.routes else None
