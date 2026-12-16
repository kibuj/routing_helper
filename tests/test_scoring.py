import pytest

from app.core import scoring


@pytest.mark.parametrize("score,g", [(0, "F"), (59.9, "F"), (60, "D"), (69.99, "D"), (70, "C"), (79.9, "C"),
                                       (80, "B"), (89.9, "B"), (90, "A"), (99.99, "A"), (100, "A+")])
def test_grade_boundaries(score, g):
    assert scoring.grade(score) == g


def test_grade_words():
    assert [scoring.grade_word(x) for x in ("F", "D", "C", "B", "A", "A+")] == \
        ["Критично", "Слабко", "Достатньо", "Добре", "Відмінно", "Відмінно"]


def test_weighted_average_and_zero_weight_disables():
    crit = {"trust": 100.0, "length": 50.0, "load": 0.0, "reach": 100.0}
    assert scoring.overall(crit, {"trust": 1, "length": 1, "load": 1, "reach": 1}) == pytest.approx(62.5)
    assert scoring.overall(crit, {"trust": 1, "length": 1, "load": 0, "reach": 1}) == pytest.approx(83.3333, abs=1e-3)


def test_all_zero_weights_is_error():
    with pytest.raises(ValueError):
        scoring.overall({"trust": 10.0}, {"trust": 0})


def test_criteria_formulas():
    m = {"UTS": 0.25, "hops": 4.0, "MLU": 0.4, "reach": 0.9}
    c = scoring.criteria(m, base_hops=3.0)
    assert c["trust"] == pytest.approx(75) and c["length"] == pytest.approx(75)
    assert c["load"] == pytest.approx(60) and c["reach"] == pytest.approx(90)
    assert "stability" not in c
    assert scoring.criteria({**m, "MLU": 1.7}, 3.0)["load"] == 0
    assert scoring.criteria({**m, "hops": 2.0}, 3.0)["length"] == 100  # коротше за M1 не дає бонусу
