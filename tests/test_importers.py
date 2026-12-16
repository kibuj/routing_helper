import pytest

from app import importers as imp


def err(fn, *a):
    with pytest.raises(imp.ImportErrorUA) as e:
        fn(*a)
    return e.value


def test_csv_ok_and_labels():
    r = imp.parse_network_csv("a,b,delay,capacity\nA,B,2,3\nB,C,1,1\nC,A,4,2\n")
    assert [n["label"] for n in r["nodes"]] == ["A", "B", "C"]
    assert r["edges"][0] == {"a": 0, "b": 1, "delay": 2.0, "capacity": 3.0}
    assert r["warnings"] == []


def test_csv_empty():
    assert "порожній" in str(err(imp.parse_network_csv, ""))


def test_csv_negative_capacity_has_line_and_column():
    e = err(imp.parse_network_csv, "a,b,delay,capacity\nA,B,1,1\nB,C,1,-5\nC,A,1,1\n")
    assert e.line == 3 and e.column == "capacity" and "додатн" in str(e)


def test_csv_not_a_number():
    e = err(imp.parse_network_csv, "a,b,delay,capacity\nA,B,abc,1\n")
    assert e.line == 2 and e.column == "delay" and "не число" in str(e)


def test_csv_duplicate_edge_and_self_loop():
    assert "дублікат" in str(err(imp.parse_network_csv, "a,b,delay,capacity\nA,B,1,1\nB,A,1,1\nB,C,1,1\n"))
    assert "самим собою" in str(err(imp.parse_network_csv, "a,b,delay,capacity\nA,A,1,1\n"))


def test_csv_missing_column():
    assert "«b»" in str(err(imp.parse_network_csv, "a,delay\nA,1\n"))


def test_csv_disconnected_is_warning():
    r = imp.parse_network_csv("a,b,delay,capacity\nA,B,1,1\nB,C,1,1\nD,E,1,1\n")
    assert len(r["nodes"]) == 5 and "незв’язна" in r["warnings"][0]


def test_csv_semicolon_and_cp1251():
    raw = "a;b;delay;capacity\nА;Б;1,5;2\nБ;В;1;1\nВ;А;1;1\n".encode("cp1251")
    r = imp.parse_network_csv(raw)
    assert r["nodes"][0]["label"] == "А" and r["edges"][0]["delay"] == 1.5


GRAPHML = """<?xml version="1.0"?><graphml xmlns="http://graphml.graphdrawing.org/xmlns">
<key id="d0" for="node" attr.name="Latitude" attr.type="double"/><key id="d1" for="node" attr.name="Longitude" attr.type="double"/>
<key id="d2" for="node" attr.name="label" attr.type="string"/><key id="d3" for="edge" attr.name="LinkSpeedRaw" attr.type="double"/>
<graph edgedefault="undirected">
<node id="0"><data key="d0">50.4</data><data key="d1">30.5</data><data key="d2">Kyiv</data></node>
<node id="1"><data key="d0">49.8</data><data key="d1">24.0</data><data key="d2">Lviv</data></node>
<node id="2"><data key="d0">46.5</data><data key="d1">30.7</data><data key="d2">Odesa</data></node>
<edge source="0" target="1"><data key="d3">10000000000</data></edge>
<edge source="1" target="2"/><edge source="2" target="1"/><edge source="0" target="2"/>
</graph></graphml>"""


def test_graphml_ok_with_coordinates():
    r = imp.parse_graphml(GRAPHML)
    assert [n["label"] for n in r["nodes"]] == ["Kyiv", "Lviv", "Odesa"]
    assert len(r["edges"]) == 3 and r["edges"][0]["capacity"] == 10.0
    assert r["edges"][0]["delay"] > 0.1 and any("Паралельні" in w for w in r["warnings"])


def test_graphml_errors():
    assert "дублікат вузла" in str(err(imp.parse_graphml, GRAPHML.replace('<node id="1">', '<node id="0">')))
    assert "некоректний XML" in str(err(imp.parse_graphml, "<graphml><graph>"))
    assert "невідомий вузол" in str(err(imp.parse_graphml, GRAPHML.replace('<edge source="1" target="2"/>', '<edge source="1" target="9"/>')))
    assert "додатн" in str(err(imp.parse_graphml, GRAPHML.replace("10000000000", "-1")))


def test_flows_csv():
    f = imp.parse_flows_csv("src,dst,volume\nA,B,2\nC,A,0.5\n", ["A", "B", "C"])
    assert f == [{"src": 0, "dst": 1, "volume": 2.0}, {"src": 2, "dst": 0, "volume": 0.5}]
    assert "немає в мережі" in str(err(imp.parse_flows_csv, "src,dst,volume\nA,Z,1\n", ["A", "B"]))
    assert "додатн" in str(err(imp.parse_flows_csv, "src,dst,volume\nA,B,0\n", ["A", "B"]))


def test_scenario_json_errors():
    assert "некоректний JSON" in str(err(imp.parse_scenario_json, "{oops"))
    assert "network" in str(err(imp.parse_scenario_json, "{}"))


def test_csv_nodes_sorted_by_label_so_ties_do_not_depend_on_row_order():
    a = imp.parse_network_csv("a,b\nB,A\nC,B\nA,C\n")
    assert [n["label"] for n in a["nodes"]] == ["A", "B", "C"]
    b = imp.parse_network_csv("a,b\nN10,N2\nN2,N1\nN1,N10\n")
    assert [n["label"] for n in b["nodes"]] == ["N1", "N2", "N10"]
