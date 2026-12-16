"""Моделі трафіку: потоки (s, t, обсяг) та масштабування до заданого навантаження λ."""
from __future__ import annotations

from .graph import Network


def build_flows(net: Network, model: str, hotspot: int | None = None, share: float = 50.0, custom=None):
    n = net.n
    flows = []
    if model == "custom":
        return [(s, t, v) for s, t, v in (custom or []) if s != t and v > 0]
    if model == "gravity":
        raw = [(s, t, net.degree(s) * net.degree(t)) for s in range(n) for t in range(n) if s != t]
        mean = sum(v for _, _, v in raw) / max(1, len(raw))
        return [(s, t, v / mean) for s, t, v in raw if v > 0]
    if model == "hotspot":
        h = hotspot if hotspot is not None else 0
        p = min(max(share, 1.0), 95.0) / 100.0
        k = p * (n - 1) / (1 - p)  # частка обсягу до вузла h дорівнює p
        return [(s, t, k if t == h else 1.0) for s in range(n) for t in range(n) if s != t]
    return [(s, t, 1.0) for s in range(n) for t in range(n) if s != t]


def scale_flows(flows, max_rho_m1: float, load: float, absolute: bool):
    """Домножує обсяги так, щоб за M1 найзавантаженіший канал мав ρ = load."""
    if absolute or max_rho_m1 <= 0:
        return list(flows), 1.0
    k = load / max_rho_m1
    return [(s, t, v * k) for s, t, v in flows], k
