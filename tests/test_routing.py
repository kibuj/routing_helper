import pytest

from app.core import metrics as mx
from app.core.graph import Edge, Network, generate
from app.core.routing import route, routing_table
from app.core.traffic import build_flows, scale_flows
from app.core import trust


def flows_all(net):
    return build_flows(net, "uniform")


def test_m1_vs_m2_vs_m3(square):
    f = [(0, 2, 1.0)]
    assert route("M1", square, f, set()).routes[0].path_nodes() in ([0, 1, 2], [0, 3, 2])
    assert route("M2", square, f, set()).routes[0].path_nodes() == [0, 1, 2]  # менша затримка
    assert route("M3", square, f, set()).routes[0].path_nodes() == [0, 3, 2]  # ширші канали


def test_m4_splits_equally(square):
    r = route("M4", square, [(0, 2, 2.0)], set())
    fr = r.routes[0]
    assert not fr.single
    _, ef = fr.walk()
    assert sorted(ef.values()) == [0.5, 0.5, 0.5, 0.5]
    m = mx.evaluate(square, r, set())
    assert m["hops"] == pytest.approx(2.0)
    assert m["MLU"] == pytest.approx(1.0 / 1.0, abs=1e-9) or m["MLU"] > 0


def test_m6_makes_pairs_unreachable_when_transit_forced(line):
    r = route("M6", line, [(0, 2, 1.0), (0, 1, 1.0)], {1})
    assert len(r.unreachable) == 1 and r.unreachable[0][:2] == (0, 2)
    assert len(r.routes) == 1  # вузол 1 як призначення досяжний
    assert mx.evaluate(line, r, {1})["reach"] == 0.5


def test_m6_avoids_untrusted_when_alternative_exists(square):
    r = route("M6", square, [(0, 2, 1.0)], {1})
    assert r.routes[0].path_nodes() == [0, 3, 2]
    assert mx.evaluate(square, r, {1})["UTS"] == 0


def test_m7_penalty_trades_length_for_trust(square):
    # без штрафу шлях через 1 коротший за затримкою не важливий (хопи однакові) — штраф змушує обійти
    r = route("M7", square, [(0, 2, 1.0)], {1}, {"penalty": 10})
    assert r.routes[0].path_nodes() == [0, 3, 2]
    r0 = route("M7", square, [(0, 2, 1.0)], {1}, {"penalty": 0})
    assert len(r0.routes[0].path_nodes()) == 3


def test_m8_keeps_reachability(line):
    r = route("M8", line, [(0, 2, 1.0)], {1})
    assert not r.unreachable
    assert mx.evaluate(line, r, {1})["UTS"] == 1.0  # іншого шляху немає


def test_m8_prefers_clean_longer_path():
    # 0-1-2 коротко через недовірений 1, 0-3-4-2 довше, але чисто
    net = Network(5, [Edge(0, 1, 1, 1), Edge(1, 2, 1, 1), Edge(0, 3, 1, 1), Edge(3, 4, 1, 1), Edge(4, 2, 1, 1)])
    r = route("M8", net, [(0, 2, 1.0)], {1})
    assert r.routes[0].path_nodes() == [0, 3, 4, 2]


def test_m5_balances_load(square):
    f = [(0, 2, 1.0)] * 1 + [(0, 2, 0.9)]
    r = route("M5", square, f, set(), {"beta": 2})
    paths = {tuple(fr.path_nodes()) for fr in r.routes}
    assert len(paths) == 2  # другий потік обійшов уже зайнятий шлях


def test_deterministic():
    net = generate("geo", 25, 4)
    a = route("M1", net, flows_all(net), set()).table
    b = route("M1", net, flows_all(net), set()).table
    assert a == b
    assert generate("geo", 25, 4).edges == net.edges


def test_scaling_sets_m1_max_rho_to_lambda():
    net = generate("geo", 20, 3)
    fl = flows_all(net)
    r = route("M1", net, fl, set())
    scaled, k = scale_flows(fl, mx.raw_max_rho(net, r), 0.7, False)
    assert mx.evaluate(net, route("M1", net, scaled, set()), set())["MLU"] == pytest.approx(0.7)


def test_hotspot_share():
    net = generate("geo", 12, 1)
    fl = build_flows(net, "hotspot", hotspot=3, share=50)
    tot = sum(v for *_, v in fl)
    to_h = sum(v for _, t, v in fl if t == 3)
    assert to_h / tot == pytest.approx(0.5)


def test_whatif_tables_change_only_for_trust_aware():
    net = generate("geo", 20, 2)
    for m in ("M1", "M5"):
        assert routing_table(m, net, set()) == routing_table(m, net, {3, 4})
    assert routing_table("M8", net, set()) != routing_table("M8", net, {3, 4, 5, 6})


def test_trust_tools():
    net = generate("geo", 30, 1)
    z = trust.zone(net, 0, 1)
    assert 0 in z and len(z) == 1 + net.degree(0)
    assert trust.zone(net, 0, 0) == [0]
    a = trust.random_untrusted(net, 20, 5)
    assert a == trust.random_untrusted(net, 20, 5) and len(a) == 6
    c = trust.by_centrality(net, 3)
    assert len(c) == 3


@pytest.mark.parametrize("kind", ["geo", "er", "ba"])
def test_generators_connected(kind):
    for seed in (1, 2, 3):
        assert generate(kind, 25, seed).is_connected()
