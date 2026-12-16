import copy
import time

import pytest

from app.scenario import validate


def test_validate_and_ukrainian_messages(gen_scn):
    assert validate(gen_scn)["ok"]
    bad = copy.deepcopy(gen_scn)
    bad["traffic"] = {"load": -1}
    r = validate(bad)
    assert not r["ok"] and r["errors"][0]["field"] == "traffic.load" and "більшим" in r["errors"][0]["message"]
    bad = copy.deepcopy(gen_scn)
    bad["trust"]["untrusted"] = [999]
    assert "немає в мережі" in validate(bad)["errors"][0]["message"]
    bad = copy.deepcopy(gen_scn)
    bad["weights"] = {"trust": 0, "length": 0, "load": 0, "reach": 0, "stability": 0}
    assert "ваги" in validate(bad)["errors"][0]["message"]
    assert not validate({"network": {"nodes": [{"id": 0}], "edges": []}})["ok"]


def test_validate_endpoint_422(api):
    r = api.post("/api/analyze", json={"scenario": {"network": {"nodes": [], "edges": []}}})
    assert r.status_code == 422 and r.json()["errors"][0]["message"]


def test_analyze_basic_shape(api, gen_scn):
    r = api.post("/api/analyze", json={"scenario": gen_scn})
    assert r.status_code == 200
    res = r.json()["result"]
    assert set(res["selected"]) == {"M1", "M6", "M8"} and res["reference"] == "M1"
    for m in res["selected"]:
        d = res["methods"][m]
        assert 0 <= d["score"]["mean"] <= 100 and d["grade"] in ("F", "D", "C", "B", "A", "A+")
        assert {"UTN", "UTP", "UTS", "hops", "stretch", "delay", "MLU", "util_avg", "util_p95",
                "overloaded_links", "overloaded_flow_share", "reach", "runtime"} <= set(d["metrics"])
    assert res["methods"]["M1"]["metrics"]["MLU"]["mean"] == pytest.approx(0.7)
    assert res["methods"]["M8"]["metrics"]["reach"]["mean"] == 1.0
    assert res["methods"]["M8"]["metrics"]["UTS"]["mean"] <= res["methods"]["M1"]["metrics"]["UTS"]["mean"]
    assert len(res["radar"]["axes"]) == 4 and res["insights"][0]["kind"] == "recommendation"


def test_analyze_is_deterministic(api, gen_scn):
    a = api.post("/api/analyze", json={"scenario": gen_scn}).json()["result"]
    b = api.post("/api/analyze", json={"scenario": gen_scn}).json()["result"]
    for m in a["selected"]:
        assert a["methods"][m]["score"] == b["methods"][m]["score"]


def test_repeats_give_confidence_interval(api, gen_scn):
    s = copy.deepcopy(gen_scn)
    s["trust"] = {"untrusted": [], "random_share": 20}
    s["repeats"] = 8
    s["vary_network"] = True
    res = api.post("/api/analyze", json={"scenario": s}).json()["result"]
    assert res["meta"]["repeats"] == 8 and res["meta"]["random"]
    assert any(res["methods"][m]["score"]["ci"] > 0 for m in res["selected"])


def test_no_repeats_without_randomness(api, gen_scn):
    s = copy.deepcopy(gen_scn)
    s["repeats"] = 10
    assert api.post("/api/analyze", json={"scenario": s}).json()["result"]["meta"]["repeats"] == 1


def test_all_methods_and_custom_traffic(api, gen_scn):
    s = copy.deepcopy(gen_scn)
    s["methods"] = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]
    s["traffic"] = {"model": "custom", "flows": [{"src": 0, "dst": 5, "volume": 3}, {"src": 2, "dst": 9, "volume": 1}], "load": 0.9}
    res = api.post("/api/analyze", json={"scenario": s}).json()["result"]
    assert len(res["methods"]) == 8
    s["traffic"]["absolute"] = True
    assert api.post("/api/analyze", json={"scenario": s}).status_code == 200


def test_whatif_adds_stability(api, gen_scn):
    s = copy.deepcopy(gen_scn)
    s["whatif"] = {"untrusted": [5, 6, 8]}
    res = api.post("/api/analyze", json={"scenario": s}).json()["result"]
    assert "stability" in res["methods"]["M8"]["criteria"]
    assert res["methods"]["M1"]["criteria"]["stability"]["mean"] == 100.0
    assert res["methods"]["M8"]["criteria"]["stability"]["mean"] <= 100.0
    w = api.post("/api/whatif", json={"scenario": gen_scn, "nodes": [5, 6, 8]}).json()
    assert w["methods"]["M1"]["changed"] == 0 and w["methods"]["M8"]["total"] == 20 * 19
    assert api.post("/api/whatif", json={"scenario": gen_scn, "nodes": []}).status_code == 422


def test_sweep_inline_and_job(api, gen_scn):
    body = {"scenario": gen_scn, "axis": "lambda", "metric": "MLU", "start": 0.2, "stop": 1.0, "points": 5}
    r = api.post("/api/sweep", json=body).json()["result"]
    assert r["x"] == [0.2, 0.4, 0.6, 0.8, 1.0]
    assert r["series"]["M1"]["mean"] == pytest.approx([0.2, 0.4, 0.6, 0.8, 1.0])
    job = api.post("/api/sweep", json={**body, "background": True}).json()["job_id"]
    for _ in range(100):
        j = api.get(f"/api/jobs/{job}").json()
        if j["status"] != "running":
            break
        time.sleep(0.05)
    assert j["status"] == "done" and j["done"] == 5 and j["result"]["x"] == r["x"]
    bad = api.post("/api/sweep", json={**body, "start": 1.0, "stop": 0.5})
    assert bad.status_code == 422


def test_sweep_untrusted_share_axis(api, gen_scn):
    body = {"scenario": gen_scn, "axis": "untrusted_share", "metric": "score", "start": 0, "stop": 40, "points": 3}
    r = api.post("/api/sweep", json=body).json()["result"]
    assert r["series"]["M1"]["mean"][0] > r["series"]["M1"]["mean"][-1]  # більше недовірених — нижча оцінка M1


def test_routes_view(api, gen_scn):
    r = api.post("/api/routes", json={"scenario": gen_scn, "method": "M8", "root": 0, "compare": True}).json()
    st = {e["status"] for e in r["edges"]}
    assert st <= {"trusted", "after_untrusted", "unused"} and "trusted" in st
    assert {e["change"] for e in r["edges"]} <= {None, "added", "removed"}


def test_trust_tool_and_generate(api):
    g = api.post("/api/network/generate", json={"kind": "ba", "n": 15, "seed": 4}).json()
    net = {"nodes": g["nodes"], "edges": g["edges"]}
    z = api.post("/api/trust/tool", json={"network": net, "tool": "zone", "center": 0, "radius": 1}).json()
    assert 0 in z["untrusted"]
    c = api.post("/api/trust/tool", json={"network": net, "tool": "centrality", "percent": 20}).json()
    assert len(c["untrusted"]) == 3
    assert api.post("/api/trust/tool", json={"network": net, "tool": "clear"}).json()["untrusted"] == []
    assert api.post("/api/network/generate", json={"kind": "geo", "n": 5000}).status_code == 422


def test_import_endpoint(api):
    r = api.post("/api/import", files={"file": ("n.csv", b"a,b,delay,capacity\nA,B,1,1\nB,C,1,1\nC,A,1,1\n")})
    assert r.status_code == 200 and r.json()["kind"] == "network"
    r = api.post("/api/import", files={"file": ("n.csv", b"a,b,delay,capacity\nA,B,1,-1\n")})
    assert r.status_code == 422 and r.json()["errors"][0]["line"] == 2


def test_templates(api):
    t = api.get("/api/templates").json()
    assert [x["id"] for x in t] == ["paper_fig2", "training_8"]
    n = api.get("/api/templates/training_8").json()
    assert len(n["nodes"]) == 8


def test_history_roundtrip(api, gen_scn):
    res = api.post("/api/analyze", json={"scenario": gen_scn}).json()["result"]
    saved = api.post("/api/history", json={"name": "Тест", "scenario": gen_scn, "result": res}).json()
    assert saved["name"] == "Тест" and saved["best"] == res["ranked"][0]
    assert any(x["id"] == saved["id"] for x in api.get("/api/history").json())
    full = api.get(f"/api/history/{saved['id']}").json()
    assert full["scenario"]["trust"]["untrusted"] == [3, 7] and full["result"]["ranked"] == res["ranked"]
    dup = api.post(f"/api/history/{saved['id']}/duplicate").json()
    assert dup["name"].endswith("(копія)")
    assert api.patch(f"/api/history/{dup['id']}", json={"name": "Нова назва"}).status_code == 200
    assert api.delete(f"/api/history/{dup['id']}").status_code == 200
    assert api.get(f"/api/history/{dup['id']}").status_code == 404


def test_glossary_endpoint(api):
    g = api.get("/api/glossary").json()
    assert len(g) >= 60 and {"id", "label", "hint", "group"} <= set(g[0])


def test_m5_routing_is_cached_between_sweep_points(gen_scn):
    from app import analysis
    from app.scenario import parse_scenario
    analysis._M5_CACHE.clear()
    s = copy.deepcopy(gen_scn)
    s["methods"] = ["M1", "M5"]
    analysis.analyze(parse_scenario(s), with_insights=False)
    assert len(analysis._M5_CACHE) == 1
    s["params"] = {"penalty": 50}  # M5 не залежить від штрафу P — той самий ключ
    analysis.analyze(parse_scenario(s), with_insights=False)
    assert len(analysis._M5_CACHE) == 1


def test_random_zone_varies_per_repeat(api, gen_scn):
    s = copy.deepcopy(gen_scn)
    s["trust"] = {"untrusted": [], "random_zone": 1}
    s["repeats"] = 6
    res = api.post("/api/analyze", json={"scenario": s}).json()["result"]
    assert res["meta"]["random"] and res["meta"]["repeats"] == 6
    z = api.post("/api/trust/tool", json={"network": {"nodes": s["network"]["nodes"], "edges": s["network"]["edges"]},
                                            "tool": "random_zone", "radius": 1, "seed": 1}).json()["untrusted"]
    assert len(z) >= 2 and res["meta"]["untrusted"] == sorted(z)  # перший повтор = зона, яку показано в інтерфейсі


def test_routes_view_returns_text_paths(api, gen_scn):
    r = api.post("/api/routes", json={"scenario": gen_scn, "method": "M6", "root": 0, "compare": True}).json()
    assert len(r["paths"]) == 19 and r["ref_paths"] and all("dst" in p for p in r["paths"])
    assert any(p["path"] for p in r["paths"])
