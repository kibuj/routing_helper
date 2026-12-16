"""Мережа (неорієнтований граф із затримками й ємностями) та генератори топологій."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Edge:
    a: int
    b: int
    delay: float
    cap: float


class Network:
    """Вузли нумеруються 0..n-1. adj[u] = відсортований список (сусід, індекс каналу)."""

    def __init__(self, n, edges, pos=None, labels=None):
        self.n = n
        self.edges = list(edges)
        self.pos = pos if pos is not None else [(0.5, 0.5)] * n
        self.labels = labels if labels is not None else [str(i + 1) for i in range(n)]
        self.adj = [[] for _ in range(n)]
        for i, e in enumerate(self.edges):
            self.adj[e.a].append((e.b, i))
            self.adj[e.b].append((e.a, i))
        for lst in self.adj:
            lst.sort()

    def degree(self, u):
        return len(self.adj[u])

    def components(self):
        comp = [-1] * self.n
        out = []
        for s in range(self.n):
            if comp[s] >= 0:
                continue
            members = [s]
            comp[s] = len(out)
            i = 0
            while i < len(members):
                u = members[i]
                i += 1
                for v, _ in self.adj[u]:
                    if comp[v] < 0:
                        comp[v] = len(out)
                        members.append(v)
            out.append(members)
        return out

    def is_connected(self):
        return self.n > 0 and len(self.components()) == 1

    def bfs_dist(self, s):
        inf = math.inf
        d = [inf] * self.n
        d[s] = 0
        q = [s]
        i = 0
        while i < len(q):
            u = q[i]
            i += 1
            for v, _ in self.adj[u]:
                if d[v] == inf:
                    d[v] = d[u] + 1
                    q.append(v)
        return d

    def within(self, center, radius):
        """Вузли в межах radius хопів від center (включно з ним)."""
        d = self.bfs_dist(center)
        return {i for i, x in enumerate(d) if x <= radius}


def spring_layout(n, pairs, seed=1, iters=None):
    """Простий Фрухтерман–Рейнгольд; результат нормовано до [0.05, 0.95]."""
    if n == 1:
        return [(0.5, 0.5)]
    rnd = random.Random(seed)
    pos = [[rnd.random(), rnd.random()] for _ in range(n)]
    k = math.sqrt(1.0 / n)
    t = 0.1
    iters = iters or (60 if n <= 100 else 30)
    for _ in range(iters):
        disp = [[0.0, 0.0] for _ in range(n)]
        for i in range(n):
            xi, yi = pos[i]
            for j in range(i + 1, n):
                dx, dy = xi - pos[j][0], yi - pos[j][1]
                d = math.sqrt(dx * dx + dy * dy) + 1e-9
                f = k * k / d / d
                disp[i][0] += dx * f
                disp[i][1] += dy * f
                disp[j][0] -= dx * f
                disp[j][1] -= dy * f
        for a, b in pairs:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            d = math.sqrt(dx * dx + dy * dy) + 1e-9
            f = d / k
            disp[a][0] -= dx * f
            disp[a][1] -= dy * f
            disp[b][0] += dx * f
            disp[b][1] += dy * f
        for i in range(n):
            dx, dy = disp[i]
            ln = math.sqrt(dx * dx + dy * dy) + 1e-9
            step = min(ln, t)
            pos[i][0] += dx / ln * step
            pos[i][1] += dy / ln * step
        t *= 0.93
    return normalize_pos(pos)


def normalize_pos(pos):
    xs = [p[0] for p in pos]
    ys = [p[1] for p in pos]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    span = max(x1 - x0, y1 - y0) or 1.0
    ox = (1 - (x1 - x0) / span) / 2
    oy = (1 - (y1 - y0) / span) / 2
    return [(0.05 + 0.9 * ((p[0] - x0) / span + ox), 0.05 + 0.9 * ((p[1] - y0) / span + oy)) for p in pos]


def _capacity(rnd):
    return 2.0 if rnd.random() < 0.3 else 1.0


def _join_components(n, edges, dist):
    """Додає найкоротші канали між компонентами, доки мережа не стане зв'язною."""
    while True:
        net = Network(n, [Edge(a, b, 1.0, 1.0) for a, b in edges.values()])
        comps = net.components()
        if len(comps) == 1:
            return
        first = set(comps[0])
        best = None
        for i in comps[0]:
            for j in range(n):
                if j not in first:
                    d = dist(i, j)
                    if best is None or d < best[0]:
                        best = (d, i, j)
        _, a, b = best
        edges[(min(a, b), max(a, b))] = (a, b)


def generate(kind: str, n: int, seed: int = 1) -> Network:
    """kind: geo (випадкова географічна), er (Erdős–Rényi), ba (Barabási–Albert)."""
    if kind not in ("geo", "er", "ba"):
        raise ValueError("Невідомий тип мережі")
    if n < 3:
        raise ValueError("Потрібно щонайменше 3 вузли")
    rnd = random.Random(seed)
    pairs = {}  # (a,b) -> (a,b)
    pos = None
    if kind == "geo":
        pos = [(rnd.random(), rnd.random()) for _ in range(n)]
        dist = lambda i, j: math.hypot(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1])
        for i in range(n):
            near = sorted((j for j in range(n) if j != i), key=lambda j: (dist(i, j), j))
            take = min(n - 1, 4 if rnd.random() < 0.4 else 3)
            for j in near[:take]:
                pairs[(min(i, j), max(i, j))] = (i, j)
        for _ in range(max(1, n // 5)):  # кілька «магістралей» — додаткова відмовостійкість
            a, b = rnd.sample(range(n), 2)
            pairs[(min(a, b), max(a, b))] = (a, b)
    elif kind == "er":
        p = min(1.0, max(3.0 / n, 4.0 / n))
        for i in range(n):
            for j in range(i + 1, n):
                if rnd.random() < p:
                    pairs[(i, j)] = (i, j)
    else:  # ba, m=2
        m = 2
        core = min(n, m + 1)
        deg = [0] * n
        for i in range(core):
            for j in range(i + 1, core):
                pairs[(i, j)] = (i, j)
                deg[i] += 1
                deg[j] += 1
        bag = [i for i in range(core) for _ in range(max(1, deg[i]))]
        for v in range(core, n):
            chosen = set()
            while len(chosen) < min(m, v):
                chosen.add(rnd.choice(bag))
            for u in chosen:
                pairs[(min(u, v), max(u, v))] = (u, v)
                bag += [u, v]
    if kind == "geo":
        _join_components(n, pairs, dist)
    else:
        tmp_pos = spring_layout(n, list(pairs.values()), seed)
        dist = lambda i, j: math.hypot(tmp_pos[i][0] - tmp_pos[j][0], tmp_pos[i][1] - tmp_pos[j][1])
        _join_components(n, pairs, dist)
        pos = spring_layout(n, list(pairs.values()), seed)
    dist = lambda i, j: math.hypot(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1])
    edges = []
    for (a, b) in sorted(pairs):
        edges.append(Edge(a, b, round(dist(a, b) * 10 + 1, 1), _capacity(rnd)))
    return Network(n, edges, pos)
