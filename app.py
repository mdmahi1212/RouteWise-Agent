"""RouteWise Flask application."""
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from routewise.simulator import Simulator
from routewise.warehouse import validate_config, demo
from routewise.algorithms import find_path, optimize_order, route_cost


def create_app():
    app = Flask(__name__)
    sim = Simulator()
    app.config["SIMULATOR"] = sim

    @app.get("/")
    def index(): return render_template("index.html")

    def response(): return jsonify({"ok": True, "state": sim.state(), "error": None})

    @app.get("/api/state")
    def state(): return response()

    @app.post("/api/configure")
    def configure():
        sim.configure(validate_config(request.get_json(force=True))); return response()

    @app.post("/api/demo")
    def load_demo(): sim.configure(demo()); return response()

    @app.post("/api/start")
    def start():
        body = request.get_json(silent=True) or {}
        if not sim.start(body.get("algorithm", "astar"), body.get("strategy", "optimized")):
            return jsonify({"ok": True, "state": sim.state(), "error": "One or more targets are unreachable."}), 200
        return response()

    @app.post("/api/tick")
    def tick(): sim.tick(); return response()

    @app.post("/api/step")
    def step():
        if sim.status == "paused": sim.status = "running"; sim.tick(); sim.status = "paused" if sim.status == "running" else sim.status
        return response()

    @app.post("/api/pause")
    def pause():
        if sim.status == "running": sim.status = "paused"
        return response()

    @app.post("/api/resume")
    def resume():
        if sim.status == "paused": sim.status = "running"
        return response()

    @app.post("/api/obstacle")
    def obstacle():
        body = request.get_json(force=True); sim.obstacle(int(body["row"]), int(body["col"]), body.get("blocked", True)); return response()

    @app.post("/api/replan")
    def replan(): sim.replans += 1; sim.plan(True); return response()

    @app.post("/api/reset")
    def reset(): sim.reset(); return response()

    @app.post("/api/benchmark")
    def benchmark():
        m = sim.map; start = m["home"]
        goal = m["products"][0] if m["products"] else start
        path_rows = []
        unit_costs = [[1]*m["width"] for _ in range(m["height"])]
        for algo, costs, title in (("bfs", unit_costs, "BFS (unweighted)"), ("astar", unit_costs, "A* (unweighted)"), ("dijkstra", m["costs"], "Dijkstra (weighted)"), ("astar", m["costs"], "A* (weighted)")):
            result = find_path(m["blocked"], costs, start, goal, algo)
            path_rows.append({"name": title, "steps": result["steps"], "cost": result["cost"], "nodes": result["explored"], "ms": round(result["elapsed_ms"], 3)})
        fixed = route_cost(m["blocked"], m["costs"], [start] + m["products"] + [start], "astar")
        nn_order = list(m["products"]); current = start; greedy = []
        while nn_order:
            best_i, best_cost = 0, float("inf")
            for i, p in enumerate(nn_order):
                cost = find_path(m["blocked"], m["costs"], current, p, "astar")["cost"]
                if cost is not None and cost < best_cost: best_i, best_cost = i, cost
            if best_cost == float("inf"): break
            current = nn_order.pop(best_i); greedy.append(current)
        nn_cost = route_cost(m["blocked"], m["costs"], [start] + greedy + [start], "astar")
        order, optimized = optimize_order(m["blocked"], m["costs"], start, m["products"], start, "astar")
        path_rows.extend([{"name": "Fixed order", "tour_cost": fixed}, {"name": "Nearest Neighbor", "tour_cost": nn_cost}, {"name": "Nearest + 2-opt", "tour_cost": optimized, "order": order}])
        return jsonify({"ok": True, "state": sim.state(), "error": None, "benchmark": path_rows})

    @app.errorhandler(ValueError)
    @app.errorhandler(KeyError)
    @app.errorhandler(TypeError)
    def invalid(exc): return jsonify({"ok": False, "state": sim.state(), "error": str(exc)}), 400

    @app.errorhandler(HTTPException)
    def http_error(exc): return jsonify({"ok": False, "state": sim.state(), "error": exc.description}), exc.code

    return app


if __name__ == "__main__": create_app().run(debug=False)
