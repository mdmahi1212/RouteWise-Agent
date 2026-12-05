import pytest

from routewise.api.server import app
from routewise.io.layout_io import LayoutError, from_json, parse_text, to_json, to_text
from routewise.io.presets import PRESETS, load_preset


@pytest.mark.parametrize("key", [k for k, _ in PRESETS])
def test_roundtrips(key):
    w = load_preset(key)
    j = to_json(w)
    w2 = from_json(j)
    assert to_json(w2) == j
    w3 = parse_text(to_text(w))
    w3.name = w.name
    assert to_json(w3) == j


def test_text_parse_errors():
    with pytest.raises(LayoutError):
        parse_text("S . ?\n. . .")
    with pytest.raises(LayoutError):
        parse_text(". . .\n. .")
    with pytest.raises(LayoutError):
        parse_text(". . .")  # no start


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    return app.test_client()


def layout(key="normal_pick_run"):
    return to_json(load_preset(key))


def test_presets_endpoints(client):
    assert client.get("/api/presets").status_code == 200
    assert client.get("/api/presets/blocked_aisle").get_json()["rows"] == 5
    r = client.get("/api/presets/nope")
    assert r.status_code == 400 and "error" in r.get_json()


def test_validate(client):
    r = client.post("/api/layout/validate", json={"layout": layout("unreachable_product")})
    d = r.get_json()
    assert r.status_code == 200 and d["ok"]
    assert any(not x["reachable"] for x in d["reachability"])
    assert client.post("/api/layout/validate", json={}).status_code == 400


def test_import_text(client):
    r = client.post("/api/layout/import", json={"text": "S . A\n. # .\n. . H"})
    assert r.status_code == 200 and r.get_json()["layout"]["rows"] == 3
    assert client.post("/api/layout/import", json={"text": "S ? A"}).status_code == 400


def test_path_and_compare(client):
    lay = layout("weighted_zones")
    r = client.post("/api/path", json={"layout": lay, "src": [0, 0], "dst": [0, 14], "algorithm": "astar"})
    assert r.status_code == 200 and r.get_json()["found"]
    r = client.post("/api/path/compare", json={"layout": lay, "src": [0, 0], "dst": [0, 14]})
    res = {x["algorithm"]: x for x in r.get_json()["results"]}
    assert res["bfs"]["cost"] > res["dijkstra"]["cost"] == res["astar"]["cost"]
    assert res["astar"]["nodes_expanded"] <= res["dijkstra"]["nodes_expanded"]
    bad = client.post("/api/path", json={"layout": lay, "src": [99, 0], "dst": [0, 1]})
    assert bad.status_code == 400
    bad = client.post("/api/path", json={"layout": lay, "src": [0, 0], "dst": [0, 1], "algorithm": "x"})
    assert bad.status_code == 400


def test_tour(client):
    r = client.post("/api/tour", json={"layout": layout(), "strategy": "2opt"})
    d = r.get_json()
    assert r.status_code == 200
    costs = {x["strategy"]: x["cost"] for x in d["results"]}
    assert costs["2opt"] <= costs["nn"] and costs["optimal"] <= costs["2opt"]
    assert client.post("/api/tour", json={"layout": layout(), "strategy": "zzz"}).status_code == 400


def test_sim_flow(client):
    r = client.post("/api/sim/start", json={"layout": layout("blocked_aisle"), "algorithm": "astar",
                                            "strategy": "2opt", "sensor_radius": 1, "seed": 3})
    assert r.status_code == 200
    sid = r.get_json()["sim_id"]
    r = client.post("/api/sim/step", json={"sim_id": sid, "n": 5})
    assert r.get_json()["state"]["tick"] == 5
    r = client.post("/api/sim/obstacle", json={"sim_id": sid, "pos": [4, 4], "action": "block"})
    assert r.status_code == 200 and r.get_json()["ok"]
    assert client.post("/api/sim/chaos", json={"sim_id": sid}).status_code == 200
    r = client.post("/api/sim/step", json={"sim_id": sid, "n": 500})
    assert r.get_json()["state"]["finished"]
    assert client.get(f"/api/sim/{sid}/state").status_code == 200
    r = client.post("/api/sim/reset", json={"sim_id": sid})
    assert r.status_code == 200 and r.get_json()["state"]["tick"] == 0
    assert client.post("/api/sim/step", json={"sim_id": "nope"}).status_code == 400
    assert client.post("/api/sim/start", json={"layout": layout(), "sensor_radius": 9}).status_code == 400


def test_bench_endpoints(client):
    r = client.post("/api/bench/quick", json={})
    assert r.status_code == 200 and r.get_json()["rows"]
    assert client.get("/api/bench/results").status_code == 200


def test_bad_json(client):
    r = client.post("/api/tour", data="not json", content_type="application/json")
    assert r.status_code == 400
    big = {"rows": 500, "cols": 5, "start": [0, 0]}
    assert client.post("/api/tour", json={"layout": big}).status_code == 400
