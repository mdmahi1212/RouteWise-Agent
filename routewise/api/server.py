"""Flask app + REST API (shell zone). The server is authoritative; the browser only renders.

Run:  python -m routewise.api.server  [--port 5000] [--no-browser]
"""
from __future__ import annotations

import argparse
import csv
import gc
import os
import random
import time
import uuid

from flask import Flask, jsonify, request, send_from_directory

from routewise.api import serialize as ser
from routewise.core.dijkstra import dijkstra_all
from routewise.core.distance_matrix import build_distance_matrix
from routewise.core.grid import SHELF, WALL
from routewise.core.merge_sort import merge_sort
from routewise.core.search import ALGORITHMS, run_search
from routewise.core.search_result import INF
from routewise.core.simulation import Simulation, validate_layout
from routewise.core.tour import HELD_KARP_MAX_K, STRATEGIES, plan_tour
from routewise.io.layout_io import LayoutError, generate_warehouse, parse_any, to_json, to_text
from routewise.io.presets import PRESETS, load_preset

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, "web")
RESULTS = os.path.join(ROOT, "bench", "results")
MAX_SIMS = 50


class BadRequest(Exception):
    """Client error -> HTTP 400 with a readable message."""


app = Flask(__name__, static_folder=os.path.join(WEB, "static"), static_url_path="/static")
SIMS: dict[str, dict] = {}   # sim_id -> {"sim", "layout_json", "params", "log_i", "search_i"}


# ---------- helpers ----------
def body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequest("request body must be a JSON object")
    return data


def get_layout(data: dict):
    if "layout" not in data:
        raise BadRequest("missing 'layout'")
    return parse_any(data["layout"])


def choice(data: dict, key: str, allowed, default: str) -> str:
    v = data.get(key, default)
    if v not in allowed:
        raise BadRequest(f"'{key}' must be one of {', '.join(allowed)}")
    return v


def as_int(data: dict, key: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int(data.get(key, default))
    except (TypeError, ValueError) as exc:
        raise BadRequest(f"'{key}' must be an integer") from exc
    if not lo <= v <= hi:
        raise BadRequest(f"'{key}' must be between {lo} and {hi}")
    return v


def cell_of(v, grid, what: str) -> int:
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise BadRequest(f"'{what}' must be [row, col]")
    r, c = int(v[0]), int(v[1])
    if not grid.in_bounds(r, c):
        raise BadRequest(f"'{what}' ({r},{c}) is outside the grid")
    return r * grid.cols + c


def timed_search(grid, src, dst, algo):
    gc_was = gc.isenabled()
    gc.disable()
    t0 = time.perf_counter_ns()
    res = run_search(grid, src, dst, algo)
    res.elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
    if gc_was:
        gc.enable()
    return res


def get_sim(data: dict) -> tuple[str, dict]:
    sid = data.get("sim_id")
    if sid not in SIMS:
        raise BadRequest("unknown or expired sim_id — start a new simulation")
    return sid, SIMS[sid]


def new_events(entry: dict) -> dict:
    a = entry["sim"].agent
    logs = [ser.log_entry(e) for e in a.log[entry["log_i"]:]]
    searches = [ser.search_record(s) for s in a.searches[entry["search_i"]:]]
    entry["log_i"] = len(a.log)
    entry["search_i"] = len(a.searches)
    return {"log": logs, "searches": searches}


def start_sim(layout_json: dict, params: dict) -> tuple[str, dict]:
    w = parse_any(layout_json)
    try:
        sim = Simulation(w, params["algorithm"], params["strategy"], params["sensor_radius"], params["seed"])
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc
    if len(SIMS) >= MAX_SIMS:
        SIMS.pop(next(iter(SIMS)))
    sid = uuid.uuid4().hex[:12]
    entry = {"sim": sim, "layout_json": layout_json, "params": params, "log_i": 0, "search_i": 0}
    SIMS[sid] = entry
    out = {"sim_id": sid, "state": ser.sim_state(sim, sid), "plan": ser.plan_info(sim)}
    out.update(new_events(entry))
    return sid, out


# ---------- errors ----------
@app.errorhandler(BadRequest)
@app.errorhandler(LayoutError)
def _bad(exc):
    return jsonify({"error": str(exc)}), 400


@app.errorhandler(404)
def _nf(_exc):
    return jsonify({"error": "not found"}), 404


@app.errorhandler(405)
def _na(_exc):
    return jsonify({"error": "method not allowed"}), 405


@app.errorhandler(Exception)
def _any(exc):
    return jsonify({"error": f"could not process request: {exc.__class__.__name__}: {exc}"}), 400


# ---------- pages ----------
@app.get("/")
def index():
    return send_from_directory(os.path.join(WEB, "templates"), "index.html")


@app.get("/bench/results/<path:name>")
def bench_file(name):
    return send_from_directory(RESULTS, name)


# ---------- presets & layouts ----------
@app.get("/api/presets")
def presets():
    return jsonify([{"key": k, "name": n} for k, n in PRESETS])


@app.get("/api/presets/<name>")
def preset(name):
    try:
        w = load_preset(name)
    except KeyError:
        raise BadRequest(f"unknown preset '{name}'")
    return jsonify(to_json(w))


@app.post("/api/layout/validate")
def validate():
    w = get_layout(body())
    g = w.grid
    errors = validate_layout(w)
    warnings = []
    reach = []
    if not errors:
        dist, _ = dijkstra_all(g, w.start)
        if dist[w.station] == INF:
            errors.append("station is unreachable from the start cell")
        for p in w.products:
            ok = dist[p.cell] != INF
            reach.append({"label": p.label, "cell": p.cell, "reachable": ok})
            if not ok:
                warnings.append(f"Product {p.label} is unreachable — it will be skipped")
            r, c = g.rc(p.cell)
            near_shelf = any(g.in_bounds(r + dr, c + dc) and g.cell_type[(r + dr) * g.cols + c + dc] in (SHELF, WALL)
                             for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)))
            if not near_shelf:
                warnings.append(f"Product {p.label} is not next to a shelf (pick face)")
    return jsonify({"ok": not errors, "errors": errors, "warnings": warnings, "reachability": reach})


@app.post("/api/layout/import")
def import_layout():
    data = body()
    if "text" in data:
        w = parse_any(str(data["text"]))
    else:
        w = get_layout(data)
    return jsonify({"layout": to_json(w), "text": to_text(w)})


@app.post("/api/layout/export")
def export_layout():
    w = get_layout(body())
    return jsonify({"layout": to_json(w), "text": to_text(w)})


@app.post("/api/layout/generate")
def generate():
    d = body()
    w = generate_warehouse(as_int(d, "rows", 30, 5, 200), as_int(d, "cols", 30, 5, 200),
                           as_int(d, "seed", 0, 0, 10**9), float(d.get("density", 0.85)),
                           as_int(d, "products", 8, 0, 30), bool(d.get("cost_zones", False)))
    return jsonify(to_json(w))


# ---------- pathfinding ----------
@app.post("/api/path")
def path():
    d = body()
    w = get_layout(d)
    algo = choice(d, "algorithm", ALGORITHMS, "astar")
    src = cell_of(d.get("src"), w.grid, "src")
    dst = cell_of(d.get("dst"), w.grid, "dst")
    return jsonify(ser.search_result(timed_search(w.grid, src, dst, algo)))


@app.post("/api/path/compare")
def path_compare():
    d = body()
    w = get_layout(d)
    src = cell_of(d.get("src", list(w.grid.rc(w.start))), w.grid, "src")
    dst = cell_of(d.get("dst"), w.grid, "dst")
    weighted = any(c != 1 for c in w.grid.cost)
    out = [ser.search_result(timed_search(w.grid, src, dst, a)) for a in ("bfs", "dijkstra", "astar")]
    return jsonify({"results": out, "weighted": weighted})


# ---------- tour ----------
@app.post("/api/tour")
def tour():
    d = body()
    w = get_layout(d)
    strategy = choice(d, "strategy", STRATEGIES, "2opt")
    errors = validate_layout(w)
    if errors:
        raise BadRequest("; ".join(errors))
    pois = [w.start] + [p.cell for p in w.products] + [w.station]
    labels = ["Robot"] + [p.label for p in w.products] + ["Station"]
    m = len(pois)
    t0 = time.perf_counter_ns()
    dm = build_distance_matrix(w.grid, pois)
    dm_ms = (time.perf_counter_ns() - t0) / 1e6
    if dm.D[0][m - 1] == INF:
        raise BadRequest("station is unreachable from the start cell")
    nodes = [j for j in range(1, m - 1) if dm.D[0][j] != INF]
    unreachable = [labels[j] for j in range(1, m - 1) if dm.D[0][j] == INF]
    results = []
    for s in STRATEGIES:
        if s == "optimal" and len(nodes) > HELD_KARP_MAX_K:
            continue
        t0 = time.perf_counter_ns()
        t = plan_tour(dm.D, 0, nodes, m - 1, s)
        ms = (time.perf_counter_ns() - t0) / 1e6
        r = ser.tour_plan(t, labels)
        r["elapsed_ms"] = round(ms, 3)
        r["legs"] = [dm.path(t.order[i], t.order[i + 1]) for i in range(len(t.order) - 1)]
        results.append(r)
    chosen = next((r for r in results if r["strategy"] == strategy), results[-1])
    return jsonify({
        "pois": pois, "labels": labels, "unreachable": unreachable,
        "matrix": [[ser.num(x) for x in row] for row in dm.D], "matrix_ms": round(dm_ms, 3),
        "results": results, "chosen": chosen, "held_karp_enabled": len(nodes) <= HELD_KARP_MAX_K,
    })


# ---------- simulation ----------
def sim_params(d: dict) -> dict:
    return {
        "algorithm": choice(d, "algorithm", ALGORITHMS, "astar"),
        "strategy": choice(d, "strategy", STRATEGIES, "2opt"),
        "sensor_radius": as_int(d, "sensor_radius", 1, 1, 3),
        "seed": as_int(d, "seed", 0, 0, 10**9),
    }


@app.post("/api/sim/start")
def sim_start():
    d = body()
    if "layout" not in d:
        raise BadRequest("missing 'layout'")
    _, out = start_sim(d["layout"], sim_params(d))
    return jsonify(out)


@app.post("/api/sim/step")
def sim_step():
    d = body()
    sid, entry = get_sim(d)
    n = as_int(d, "n", 1, 1, 10000)
    until_decision = bool(d.get("until_decision", False))
    sim = entry["sim"]
    if until_decision:
        # step until a DECIDE rule other than plain movement fires
        for _ in range(n):
            before = len(sim.agent.log)
            sim.step(1)
            if sim.finished() or any(e.rule not in ("R7", "SENSE", "EVENT") for e in sim.agent.log[before:]):
                break
    else:
        sim.step(n)
    out = {"state": ser.sim_state(sim, sid)}
    out.update(new_events(entry))
    return jsonify(out)


@app.post("/api/sim/obstacle")
def sim_obstacle():
    d = body()
    sid, entry = get_sim(d)
    sim = entry["sim"]
    cell = cell_of(d.get("pos"), sim.world.grid, "pos")
    action = choice(d, "action", ("block", "unblock"), "block")
    ok, msg = sim.apply_obstacle(cell, action)
    out = {"ok": ok, "message": msg, "state": ser.sim_state(sim, sid)}
    out.update(new_events(entry))
    return jsonify(out)


@app.post("/api/sim/chaos")
def sim_chaos():
    d = body()
    sid, entry = get_sim(d)
    sim = entry["sim"]
    cell = sim.chaos()
    out = {"ok": cell != -1, "cell": cell,
           "message": "Chaos blocked a cell ahead of the robot" if cell != -1 else
           "No cell at least 3 steps ahead to block", "state": ser.sim_state(sim, sid)}
    out.update(new_events(entry))
    return jsonify(out)


@app.get("/api/sim/<sid>/state")
def sim_get(sid):
    if sid not in SIMS:
        raise BadRequest("unknown or expired sim_id")
    e = SIMS[sid]
    a = e["sim"].agent
    return jsonify({"state": ser.sim_state(e["sim"], sid), "plan": ser.plan_info(e["sim"]),
                    "log": [ser.log_entry(x) for x in a.log]})


@app.post("/api/sim/reset")
def sim_reset():
    d = body()
    sid, entry = get_sim(d)
    SIMS.pop(sid, None)
    _, out = start_sim(entry["layout_json"], entry["params"])
    return jsonify(out)


# ---------- benchmarks ----------
@app.post("/api/bench/quick")
def bench_quick():
    """Small in-browser benchmark (<= ~3 s): time and expansions vs grid size."""
    d = request.get_json(silent=True) or {}
    seed = int(d.get("seed", 1)) if isinstance(d, dict) else 1
    rng = random.Random(seed)
    sizes = [10, 20, 30, 40, 60]
    rows = []
    deadline = time.perf_counter() + 3.0
    for n in sizes:
        w = generate_warehouse(n, n, seed=rng.randint(0, 10**6), shelf_density=0.7, n_products=0)
        src, dst = 0, w.grid.n - 1
        for a in ("bfs", "dijkstra", "astar"):
            times, exp = [], 0
            for _ in range(5):
                r = timed_search(w.grid, src, dst, a)
                times.append(r.elapsed_ms)
                exp = r.nodes_expanded
            times = merge_sort(times)  # our own merge sort, median of 5 runs
            rows.append({"n": n, "V": n * n, "algorithm": a, "ms": round(times[len(times) // 2], 3),
                         "nodes_expanded": exp})
        if time.perf_counter() > deadline:
            break
    return jsonify({"rows": rows})


@app.get("/api/bench/results")
def bench_results():
    out = {"csv": {}, "png": [], "summary": ""}
    if os.path.isdir(RESULTS):
        for name in merge_sort(os.listdir(RESULTS)):
            p = os.path.join(RESULTS, name)
            if name.endswith(".csv"):
                with open(p, newline="", encoding="utf-8") as fh:
                    out["csv"][name] = list(csv.DictReader(fh))
            elif name.endswith(".png"):
                out["png"].append(name)
            elif name == "SUMMARY.md":
                with open(p, encoding="utf-8") as fh:
                    out["summary"] = fh.read()
    return jsonify(out)


def main() -> None:
    ap = argparse.ArgumentParser(description="RouteWise-Agent server")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    import threading  # local imports: not needed when running in the browser (Pyodide)
    import webbrowser
    url = f"http://127.0.0.1:{args.port}/"
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"RouteWise-Agent running at {url}  (Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=False)


if __name__ == "__main__":
    main()
