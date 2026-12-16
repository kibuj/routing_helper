import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["ROUTING_DATA_DIR"] = tempfile.mkdtemp(prefix="rh_test_")

import pytest  # noqa: E402

from app.core.graph import Edge, Network  # noqa: E402


@pytest.fixture
def square():
    """0-1-2 і 0-3-2: два шляхи між 0 і 2; вузол 1 «короткий», вузол 3 «довгий» за затримкою."""
    return Network(4, [Edge(0, 1, 1.0, 1.0), Edge(1, 2, 1.0, 1.0), Edge(0, 3, 5.0, 2.0), Edge(3, 2, 5.0, 2.0)])


@pytest.fixture
def line():
    """0-1-2: єдиний шлях проходить через вузол 1."""
    return Network(3, [Edge(0, 1, 1.0, 1.0), Edge(1, 2, 1.0, 1.0)])


def scenario_dict(net_nodes, net_edges, **kw):
    d = {"network": {"nodes": net_nodes, "edges": net_edges}}
    d.update(kw)
    return d


@pytest.fixture
def api():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture
def gen_scn(api):
    g = api.post("/api/network/generate", json={"kind": "geo", "n": 20, "seed": 2}).json()
    return {"network": {"nodes": g["nodes"], "edges": g["edges"], "generator": g["generator"]},
            "trust": {"untrusted": [3, 7]}, "methods": ["M1", "M6", "M8"], "reference": "M1"}
