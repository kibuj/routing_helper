"""Інструменти довіри: зона навколо вузла, випадкова частка, найпотужніші вузли."""
from __future__ import annotations

import math
import random

from .graph import Network
from .routing import INF, dijkstra


def zone(net: Network, center: int, radius: int):
    return sorted(net.within(center, radius))


def random_untrusted(net: Network, share_percent: float, seed: int):
    k = round(net.n * share_percent / 100.0)
    return sorted(random.Random(seed).sample(range(net.n), min(k, net.n)))


def random_zone(net: Network, radius: int, seed: int):
    """Зона навколо випадкового вузла (центр залежить від seed)."""
    return zone(net, random.Random(seed).randrange(net.n), radius)


def by_centrality(net: Network, count: int):
    """Вузли, через які проходить найбільше найкоротших шляхів за хопами (транзитне навантаження)."""
    score = [0] * net.n
    for s in range(net.n):
        dist, prev, _ = dijkstra(net, s, lambda e, v: 1.0)
        size = [1] * net.n
        for v in sorted((i for i in range(net.n) if dist[i] < INF and i != s), key=lambda i: (-dist[i], i)):
            size[prev[v]] += size[v]
            score[v] += size[v] - 1
    order = sorted(range(net.n), key=lambda i: (-score[i], i))
    return sorted(order[:max(0, min(count, net.n))])


def count_from_percent(n: int, percent: float) -> int:
    return max(1, math.ceil(n * percent / 100.0))
