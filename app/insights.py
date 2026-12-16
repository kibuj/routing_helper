"""Висновки за шаблонами: без LLM, лише правила над результатами розрахунку."""
from __future__ import annotations

from .core.scoring import CRITERIA_UA

APPLICABILITY = {
    "M1": "M1 доречний, коли довіра й навантаження неважливі, а потрібні найкоротші шляхи за кількістю хопів.",
    "M2": "M2 доречний для трафіку, чутливого до затримки, коли довіра й завантаження не критичні.",
    "M3": "M3 доречний у мережах із різними ємностями каналів: шляхи йдуть широкими каналами.",
    "M4": "M4 доречний, коли є багато рівнозначних шляхів і потрібно розподілити навантаження між ними.",
    "M5": "M5 доречний при нерівномірному трафіку, коли головне — не перевантажувати канали.",
    "M6": "M6 доречний, коли транзит через недовірені вузли неприпустимий і ви готові втратити досяжність частини пар.",
    "M7": "M7 доречний, коли потрібен налаштовуваний компроміс між довірою та довжиною шляху (підберіть штраф P).",
    "M8": "M8 доречний, коли довіра важлива, але досяжність треба зберегти: недовірений транзит лишається лише там, де обійти його неможливо.",
}


def plural(n, one, few, many):
    n = abs(int(round(n)))
    k, h = n % 10, n % 100
    if k == 1 and h != 11:
        return one
    if 2 <= k <= 4 and not (12 <= h <= 14):
        return few
    return many


def num(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def pts(x):
    r = int(round(x))
    return f"{'+' if r > 0 else '−' if r < 0 else ''}{abs(r)} {plural(r, 'пункт', 'пункти', 'пунктів')}"


def pct_change(new, old):
    if abs(old) < 1e-12:
        return None
    return (new / old - 1.0) * 100.0


def _pct_text(p):
    r = int(round(abs(p)))
    return f"{'+' if p > 0 else '−'}{r}%"


def _active(res, scn):
    keys = [k for k, w in res["weights"].items() if w > 0]
    return [k for k in res["methods"][res["ranked"][0]]["criteria"] if k in keys]


def build_insights(res, scn):
    out = []
    M, ref, sel, ranked = res["methods"], res["reference"], res["selected"], res["ranked"]
    best = ranked[0]
    score = lambda m: M[m]["score"]["mean"]
    active = _active(res, scn)
    low = lambda k: CRITERIA_UA[k].lower()

    if len(sel) == 1:
        m = sel[0]
        crit = {k: M[m]["criteria"][k]["mean"] for k in active}
        top = max(crit, key=crit.get)
        weak = min(crit, key=crit.get)
        out.append({"kind": "recommendation", "text":
                    f"{m}: оцінка {int(round(score(m)))} ({M[m]['grade']}). Сильна сторона — {low(top)} "
                    f"({int(round(crit[top]))}), слабка — {low(weak)} ({int(round(crit[weak]))})."})
    else:
        text = f"За вашими пріоритетами найкраще підходить {best}: оцінка {int(round(score(best)))} ({M[best]['grade']})."
        second = ranked[1]
        d_second = score(best) - score(second)
        close = abs(d_second) < 0.02 * max(score(best), 1.0)
        if best == ref:
            text += " Це сам еталон: жоден інший метод не дає вищої оцінки за вашими вагами."
        elif not M[best]["delta"]["significant"]:
            text += f" Від еталона {ref} вона суттєво не відрізняється."
        else:
            cd = {k: M[best]["delta"]["criteria"][k] for k in active}
            adv = max(cd, key=cd.get)
            cost = min(cd, key=cd.get)
            text += f" Основна перевага проти еталона {ref} — {low(adv)} ({pts(cd[adv])})"
            text += f"; основна ціна — {low(cost)} ({pts(cd[cost])})." if cd[cost] < -0.5 else "."
        if close and second != ref and best != second:
            text += f" {best} і {second} за оцінкою практично не відрізняються."
        out.append({"kind": "recommendation", "text": text})

        for m in sel:
            if m == ref:
                continue
            a, r = M[m]["metrics"], M[ref]["metrics"]
            parts = []
            p = pct_change(a["UTN"]["mean"], r["UTN"]["mean"])
            if p is None:
                parts.append("недовірений транзит без змін" if a["UTN"]["mean"] < 1e-9
                             else f"недовірений транзит {num(a['UTN']['mean'])}")
            elif abs(p) >= 0.5:
                parts.append(f"недовірений транзит {_pct_text(p)} (з {num(r['UTN']['mean'])} до {num(a['UTN']['mean'])})")
            else:
                parts.append("недовірений транзит без змін")
            p = pct_change(a["hops"]["mean"], r["hops"]["mean"])
            if p is not None and abs(p) >= 0.5:
                parts.append(f"шляхи {'довші' if p > 0 else 'коротші'} на {int(round(abs(p)))}% "
                             f"({num(r['hops']['mean'])} → {num(a['hops']['mean'])} хопа)")
            else:
                parts.append("довжина шляхів майже не змінилась")
            p = pct_change(a["MLU"]["mean"], r["MLU"]["mean"])
            parts.append(f"MLU {_pct_text(p)}" if p is not None and abs(p) >= 0.5 else "MLU без змін")
            d = M[m]["delta"]
            if d["significant"]:
                verdict = f"Загальна оцінка {'вища' if d['mean'] > 0 else 'нижча'} на {pts(abs(d['mean']))[:]}".replace("+", "")
            else:
                verdict = "Суттєвої різниці в загальній оцінці немає"
                if res["meta"]["repeats"] > 1:
                    verdict += " (різниця в межах довірчого інтервалу)"
            out.append({"kind": "comparison", "text": f"{m} порівняно з {ref}: " + ", ".join(parts) + f". {verdict}."})

        bests = []
        for k in active:
            val = {m: M[m]["criteria"][k]["mean"] for m in sel}
            top = max(val.values())
            winners = [m for m in sel if val[m] >= top - 0.05]
            if len(winners) == len(sel):
                txt = f"{low(k)} — однаково в усіх методів ({int(round(top))})"
            else:
                shown = winners if len(winners) <= 3 else winners[:2]
                names = " і ".join(shown) if len(shown) <= 2 else ", ".join(shown[:-1]) + " і " + shown[-1]
                if len(winners) > 3:
                    names += f" та ще {len(winners) - 2}"
                txt = f"{low(k)} — {names} ({int(round(top))})"
            lost = [w for w in winners if k != "reach" and M[w]["metrics"]["reach"]["mean"] < 0.999]
            if lost:
                un = 100 * (1 - M[lost[0]]["metrics"]["reach"]["mean"])
                txt += f", але {lost[0]} лишає недосяжними {int(round(un))}% пар"
            bests.append(txt)
        out.append({"kind": "best", "text": "Найкращі за критеріями: " + "; ".join(bests) + "."})

    for m in sel:
        out.append({"kind": "applicability", "text": APPLICABILITY[m]})

    meta = res["meta"]
    if meta["untrusted_mean"] == 0:
        out.append({"kind": "warning", "text":
                    "Недовірених вузлів немає: оцінка «Безпека» однакова для всіх методів. Позначте вузли на кроці 2."})
    else:
        blind = [m for m in sel if m in ("M1", "M2", "M3", "M4", "M5")]
        if blind:
            out.append({"kind": "warning", "text":
                        f"{', '.join(blind)} не враховують довіру: вони можуть пропускати трафік через недовірені вузли."})
    for m in sel:
        mt = M[m]["metrics"]
        if mt["unreachable"]["mean"] >= 0.5:
            k = int(round(mt["unreachable"]["mean"]))
            out.append({"kind": "warning", "text":
                        f"{m}: {k} {plural(k, 'пара', 'пари', 'пар')} вузлів недосяжні "
                        f"(досяжність {int(round(100 * mt['reach']['mean']))}%)."})
        if mt["MLU"]["mean"] > 1 + 1e-9:
            k = int(round(mt["overloaded_links"]["mean"]))
            out.append({"kind": "warning", "text":
                        f"{m}: {k} {plural(k, 'канал', 'канали', 'каналів')} перевантажено (MLU {num(mt['MLU']['mean'])})."})
    aware = [m for m in sel if m in ("M6", "M7", "M8") and M[m]["metrics"]["MLU"]["mean"] > 0.9]
    if aware:
        out.append({"kind": "warning", "text":
                    f"{', '.join(aware)} не враховують завантаження каналів, а воно вже близьке до межі."})
    if meta["random"] and meta["repeats"] < 10:
        out.append({"kind": "warning", "text":
                    "Результат залежить від випадкової вибірки (seed). Збільшіть кількість повторів, щоб побачити розкид."})
    elif meta["network_generated"] and not meta["random"]:
        out.append({"kind": "warning", "text":
                    "Мережу згенеровано з одним seed: інший seed може дати інші висновки."})
    return out
