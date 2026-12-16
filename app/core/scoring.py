"""Критерії 0–100, загальна оцінка й літерна шкала."""
from __future__ import annotations

CRITERIA = ["trust", "length", "load", "reach", "stability"]
CRITERIA_UA = {"trust": "Безпека", "length": "Довжина шляхів", "load": "Завантаження",
               "reach": "Досяжність", "stability": "Стабільність"}

GRADE_EDGES = [(100.0, "A+"), (90.0, "A"), (80.0, "B"), (70.0, "C"), (60.0, "D")]
GRADE_WORDS = {"A+": "Відмінно", "A": "Відмінно", "B": "Добре", "C": "Достатньо", "D": "Слабко", "F": "Критично"}


def grade(score: float) -> str:
    s = round(score, 9)
    for edge, g in GRADE_EDGES:
        if s >= edge:
            return g
    return "F"


def grade_word(g: str) -> str:
    return GRADE_WORDS[g]


def criteria(m: dict, base_hops: float, stability: float | None = None) -> dict:
    """m — показники методу; base_hops — середня довжина шляху за M1."""
    h = m["hops"]
    length = 100.0 if h <= 0 else 100.0 * min(1.0, base_hops / h)
    out = {
        "trust": 100.0 * (1.0 - m["UTS"]),
        "length": length,
        "load": 100.0 * (1.0 - min(1.0, m["MLU"])),
        "reach": 100.0 * m["reach"],
    }
    if stability is not None:
        out["stability"] = stability
    return out


def overall(crit: dict, weights: dict) -> float:
    """Зважене середнє; вага 0 вимикає критерій."""
    num = den = 0.0
    for k, v in crit.items():
        w = float(weights.get(k, 0))
        num += w * v
        den += w
    if den <= 0:
        raise ValueError("Усі ваги дорівнюють нулю")
    return num / den


def breakdown(crit: dict, weights: dict) -> list:
    den = sum(float(weights.get(k, 0)) for k in crit) or 1.0
    return [{"key": k, "label": CRITERIA_UA[k], "value": v, "weight": weights.get(k, 0),
             "contribution": float(weights.get(k, 0)) * v / den} for k, v in crit.items()]
