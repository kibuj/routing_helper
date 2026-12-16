import copy

from app.analysis import analyze
from app.insights import plural
from app.scenario import parse_scenario


def run(gen_scn, **kw):
    s = copy.deepcopy(gen_scn)
    s.update(kw)
    return analyze(parse_scenario(s))


def texts(res, kind=None):
    return [i["text"] for i in res["insights"] if kind is None or i["kind"] == kind]


def test_plural():
    assert [plural(n, "пара", "пари", "пар") for n in (1, 2, 5, 11, 12, 21, 22, 25)] == \
        ["пара", "пари", "пар", "пар", "пар", "пара", "пари", "пар"]


def test_recommendation_and_comparison(gen_scn):
    res = run(gen_scn, methods=["M1", "M6", "M8"])
    rec = texts(res, "recommendation")[0]
    assert rec.startswith("За вашими пріоритетами найкраще підходить")
    assert any("порівняно з M1" in t for t in texts(res, "comparison"))
    assert any(t.startswith("Найкращі за критеріями") for t in texts(res, "best"))


def test_no_difference_wording_for_identical_methods(gen_scn):
    res = run(gen_scn, methods=["M1", "M7"], trust={"untrusted": []})
    assert any("Суттєвої різниці" in t for t in texts(res, "comparison"))
    assert any("Недовірених вузлів немає" in t for t in texts(res, "warning"))


def test_unreachability_warning(gen_scn):
    # вузол-міст: роблять недовіреними багато вузлів, щоб M6 щось втратив
    s = copy.deepcopy(gen_scn)
    s["trust"] = {"untrusted": list(range(0, 12))}
    s["methods"] = ["M1", "M6"]
    res = analyze(parse_scenario(s))
    assert any("недосяжні" in t for t in texts(res, "warning"))
    assert any("не враховують довіру" in t for t in texts(res, "warning"))


def test_single_method_has_no_comparison(gen_scn):
    res = run(gen_scn, methods=["M8"])
    assert not texts(res, "comparison")
    assert "Сильна сторона" in texts(res, "recommendation")[0]


def test_reference_best_wording(gen_scn):
    res = run(gen_scn, methods=["M1", "M2"], trust={"untrusted": []}, reference="M1")
    assert "Від еталона" in texts(res, "recommendation")[0] or "еталон" in texts(res, "recommendation")[0]
