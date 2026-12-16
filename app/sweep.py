"""Залежність показника від параметра (λ, частка недовірених, штраф P) із довірчими смугами."""
from __future__ import annotations

from typing import Callable, Optional

from .analysis import analyze
from .scenario import Scenario, require_valid

AXES = {
    "lambda": {"label": "Рівень навантаження λ", "lo": 0.1, "hi": 1.5},
    "untrusted_share": {"label": "Частка недовірених вузлів, %", "lo": 0.0, "hi": 50.0},
    "penalty": {"label": "Штраф P", "lo": 0.0, "hi": 100.0},
}
METRICS = {
    "score": "Загальна оцінка", "MLU": "Максимальне завантаження (MLU)", "UTN": "Недовірений транзит (UTN)",
    "UTS": "Трафік через недовірені вузли (UTS)", "hops": "Середня довжина шляху", "reach": "Досяжність",
    "stretch": "Подовження шляху", "delay": "Середня затримка", "util_avg": "Середнє завантаження",
}


def _apply(scn: Scenario, axis: str, x: float) -> Scenario:
    d = scn.model_dump()
    if axis == "lambda":
        d["traffic"]["load"] = x
    elif axis == "untrusted_share":
        d["trust"]["random_share"] = x
    elif axis == "penalty":
        d["params"]["penalty"] = x
    return Scenario.model_validate(d)


def sweep(scn: Scenario, axis: str, metric: str, start: float, stop: float, points: int,
          progress: Optional[Callable[[int, int], None]] = None):
    if axis not in AXES:
        raise ValueError("Невідома вісь")
    if metric not in METRICS:
        raise ValueError("Невідомий показник")
    if points < 2 or points > 30:
        raise ValueError("Кількість точок має бути від 2 до 30")
    if not start < stop:
        raise ValueError("Початок діапазону має бути меншим за кінець")
    if axis == "lambda" and scn.traffic.absolute:
        raise ValueError("Для абсолютних обсягів рівень навантаження не змінюється")
    require_valid(scn)
    xs = [round(start + (stop - start) * i / (points - 1), 6) for i in range(points)]
    series = {m: {"mean": [], "ci": []} for m in scn.methods}
    for i, x in enumerate(xs):
        res = analyze(_apply(scn, axis, x), with_insights=False)
        for m in scn.methods:
            v = res["methods"][m]["score"] if metric == "score" else res["methods"][m]["metrics"][metric]
            series[m]["mean"].append(v["mean"])
            series[m]["ci"].append(v["ci"])
        if progress:
            progress(i + 1, len(xs))
    return {"axis": axis, "axis_label": AXES[axis]["label"], "metric": metric,
            "metric_label": METRICS[metric], "x": xs, "series": series}
