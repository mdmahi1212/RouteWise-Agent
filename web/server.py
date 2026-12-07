"""Flask JSON API and static file server for the RouteWise web UI.

The server is stateless: the browser sends the whole warehouse layout with
each request, and the server rebuilds a WarehouseGrid and calls the existing
algorithm and controller modules.
"""

from pathlib import Path
from time import perf_counter

from urllib.error import HTTPError, URLError

from flask import Flask, jsonify, request, send_from_directory

from src.ai import providers as ai_providers
from src.ai.assistant import AssistantConfigurationError
from src.algorithms.astar import astar
from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.benchmark.benchmark_runner import DEFAULT_SCENARIOS, BenchmarkRunner
from src.services.fleet_controller import FleetController
from src.services.simulation_controller import RoutePlanningError, SimulationController
from src.storage.sqlite_repository import SQLiteRepository
from src.warehouse.graph import WarehouseGraph
from src.warehouse.grid import OBSTACLE, SHELF, WarehouseGrid

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
PATHFINDERS = {"bfs": bfs, "dijkstra": dijkstra, "astar": astar}
MAX_GRID = 60


class BadRequest(ValueError):
    pass


def _cell(value):
    return int(value[0]), int(value[1])


def build_grid(layout):
    """Turn the browser's layout JSON into a WarehouseGrid."""
    rows, cols = int(layout["rows"]), int(layout["cols"])
    if not (2 <= rows <= MAX_GRID and 2 <= cols <= MAX_GRID):
        raise BadRequest(f"Grid size must be between 2 and {MAX_GRID}.")
    homes = [_cell(home) for home in layout.get("homes", [])]
    if not 1 <= len(homes) <= 3:
        raise BadRequest("Place one to three robots.")

    grid = WarehouseGrid(rows, cols)
    grid.set_start(*homes[0])
    if len(homes) > 1:
        grid.set_robot_starts(homes[1:])
    for pickup in layout.get("pickups", []):
        grid.add_pickup(str(pickup["id"]), int(pickup["r"]), int(pickup["c"]))
    for row, col in (_cell(cell) for cell in layout.get("shelves", [])):
        grid.add_shelf(row, col)
    for row, col in (_cell(cell) for cell in layout.get("obstacles", [])):
        grid.add_obstacle(row, col)
    return grid


def grid_to_layout(grid):
    shelves, obstacles = [], []
    for row in range(grid.rows):
        for col in range(grid.columns):
            if grid.cells[row][col] == SHELF:
                shelves.append([row, col])
            elif grid.cells[row][col] == OBSTACLE:
                obstacles.append([row, col])
    return {
        "rows": grid.rows,
        "cols": grid.columns,
        "shelves": shelves,
        "obstacles": obstacles,
        "pickups": [{"id": item, "r": row, "c": col} for item, row, col in grid.pickups],
        "homes": [list(grid.start)] + [list(cell) for cell in grid.extra_robot_starts],
    }


def _as_lists(path):
    return [list(cell) for cell in path]


def _steps(route):
    return sum(1 for index in range(len(route) - 1) if route[index] != route[index + 1])


def plan(layout, algorithm, optimize):
    grid = build_grid(layout)
    homes = [_cell(home) for home in layout["homes"]]
    positions = [_cell(cell) for cell in layout.get("positions") or layout["homes"]]
    if len(positions) != len(homes):
        raise BadRequest("Each robot needs exactly one position.")

    if len(homes) == 1:
        return _plan_single(grid, homes[0], positions[0], algorithm, optimize)

    controller = FleetController(grid)
    controller.positions = tuple(positions)
    result = controller.plan_route(algorithm, optimize=optimize)
    robots = []
    for index, route in enumerate(controller.routes):
        robots.append({
            "route": _as_lists(route),
            "pickups": list(controller.orders[index]),
            "steps": _steps(route),
            "finish_tick": len(route) - 1,
        })
    return {
        "robots": robots,
        "item_order": result["item_order"],
        "distance": result["distance"],
        "makespan": result["makespan"],
        "duration_ms": result["duration_ms"],
        "improvement_percent": result["improvement_percent"],
        "method": "Greedy insertion" + (" + 2-opt" if optimize else "") + " + space-time A*",
    }


def _plan_single(grid, home, position, algorithm, optimize):
    pathfinder = PATHFINDERS[algorithm]
    graph = WarehouseGraph(grid)
    started = perf_counter()
    if not grid.pickups:
        path, _, _ = pathfinder(graph, position, home)
        if path is None:
            raise RoutePlanningError("The robot cannot reach its home cell.")
        route, order, improvement = path, [], 0.0
    else:
        controller = SimulationController(grid, pathfinder=algorithm)
        controller.robot_position = position
        result = controller.plan_route(optimize=optimize)
        route, order = result["route"], result["item_order"]
        improvement = result["improvement_percent"]
        if position != home:
            # The tour returns to where the robot stands; send it home instead.
            last_cell = grid.get_pickup_coordinate(order[-1])
            last_index = len(route) - 1
            while route[last_index] != last_cell:
                last_index -= 1
            home_path, _, _ = pathfinder(graph, last_cell, home)
            if home_path is None:
                raise RoutePlanningError("The robot cannot reach its home cell.")
            route = route[:last_index + 1] + home_path[1:]
    if len(route) == 1:
        route = route + route
    return {
        "robots": [{
            "route": _as_lists(route),
            "pickups": order,
            "steps": _steps(route),
            "finish_tick": len(route) - 1,
        }],
        "item_order": order,
        "distance": _steps(route),
        "makespan": len(route) - 1,
        "duration_ms": (perf_counter() - started) * 1000,
        "improvement_percent": improvement,
        "method": "Nearest Neighbor" + (" + 2-opt" if optimize else ""),
    }


def search(layout, algorithm, start, goal):
    grid = build_grid(layout)
    graph = WarehouseGraph(grid)
    started = perf_counter()
    path, distance, explored = PATHFINDERS[algorithm](graph, start, goal)
    elapsed = (perf_counter() - started) * 1000
    return {
        "algorithm": algorithm,
        "path": _as_lists(path) if path else None,
        "distance": distance if path else None,
        "explored": [list(graph.vertex_to_coordinate(vertex)) for vertex in explored],
        "time_ms": elapsed,
    }


def compare(layout, start, goal, repetitions=5):
    grid = build_grid(layout)
    graph = WarehouseGraph(grid)
    searches = []
    for name, pathfinder in PATHFINDERS.items():
        total = 0.0
        for _ in range(repetitions):
            started = perf_counter()
            path, distance, explored = pathfinder(graph, start, goal)
            total += (perf_counter() - started) * 1000
        searches.append({
            "algorithm": name,
            "distance": distance if path else None,
            "explored": len(explored),
            "time_ms": total / repetitions,
        })

    tours = []
    if grid.pickups:
        for optimize in (False, True):
            controller = SimulationController(build_grid(layout), pathfinder="astar")
            try:
                result = controller.plan_route(optimize=optimize)
                tours.append({
                    "method": "Nearest Neighbor" + (" + 2-opt" if optimize else ""),
                    "distance": result["distance"],
                    "time_ms": result["duration_ms"],
                })
            except RoutePlanningError:
                tours.append({"method": "Nearest Neighbor" + (" + 2-opt" if optimize else ""),
                              "distance": None, "time_ms": None})
    return {"searches": searches, "tours": tours}


def create_app(database_path=None):
    app = Flask(__name__, static_folder=None)
    repository = SQLiteRepository(database_path or ROOT / "data" / "routewise.db")

    @app.errorhandler(BadRequest)
    @app.errorhandler(ValueError)
    @app.errorhandler(KeyError)
    @app.errorhandler(TypeError)
    def bad_request(error):
        message = error.args[0] if error.args else str(error)
        return jsonify({"error": str(message)}), 400

    @app.errorhandler(RoutePlanningError)
    def planning_error(error):
        return jsonify({"error": str(error)}), 422

    @app.errorhandler(AssistantConfigurationError)
    def ai_config_error(error):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(RuntimeError)
    def ai_runtime_error(error):
        return jsonify({"error": str(error)}), 502

    def body():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise BadRequest("Expected a JSON object.")
        return payload

    def algorithm_of(payload):
        name = str(payload.get("algorithm", "astar")).lower()
        if name not in PATHFINDERS:
            raise BadRequest("Algorithm must be bfs, dijkstra or astar.")
        return name

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/<path:filename>")
    def static_files(filename):
        return send_from_directory(STATIC, filename)

    @app.post("/api/plan")
    def api_plan():
        payload = body()
        return jsonify(plan(payload["layout"], algorithm_of(payload), bool(payload.get("optimize"))))

    @app.post("/api/search")
    def api_search():
        payload = body()
        return jsonify(search(payload["layout"], algorithm_of(payload),
                              _cell(payload["start"]), _cell(payload["goal"])))

    @app.post("/api/compare")
    def api_compare():
        payload = body()
        return jsonify(compare(payload["layout"], _cell(payload["start"]), _cell(payload["goal"])))

    @app.get("/api/scenarios")
    def api_scenarios():
        return jsonify([
            {"name": s.name, "rows": s.rows, "cols": s.columns,
             "pickups": s.pickup_count, "density": s.obstacle_density}
            for s in DEFAULT_SCENARIOS
        ])

    @app.post("/api/benchmark")
    def api_benchmark():
        payload = body()
        names = payload.get("scenarios") or [s.name for s in DEFAULT_SCENARIOS]
        repetitions = int(payload.get("repetitions", 3))
        if not 1 <= repetitions <= 10:
            raise BadRequest("Repetitions must be between 1 and 10.")
        runner = BenchmarkRunner(repository)
        records = []
        for scenario in DEFAULT_SCENARIOS:
            if scenario.name in names:
                records.extend(runner.run_scenario(scenario, repetitions))
        return jsonify(records)

    @app.get("/api/layouts")
    def api_layouts():
        return jsonify(repository.list_warehouses())

    @app.get("/api/layouts/<name>")
    def api_load_layout(name):
        return jsonify(grid_to_layout(repository.load_warehouse(name)))

    @app.post("/api/layouts")
    def api_save_layout():
        payload = body()
        name = str(payload.get("name", "")).strip()
        repository.save_warehouse(name, build_grid(payload["layout"]))
        return jsonify({"saved": name})

    # ---------- AI assistant ----------
    # Keys sent by the browser are used for this one request and never stored.
    @app.get("/api/ai/providers")
    def api_ai_providers():
        return jsonify(ai_providers.discover(refresh=request.args.get("refresh") == "1"))

    @app.post("/api/ai/models")
    def api_ai_models():
        payload = body()
        try:
            models = ai_providers.list_api_models(str(payload.get("provider", "")), payload.get("apiKey") or None, payload.get("baseUrl") or None)
        except HTTPError as error:
            raise RuntimeError(f"The provider refused the model list (HTTP {error.code}). Check the key.") from error
        except (URLError, OSError) as error:
            raise RuntimeError(f"Could not reach the provider: {error}") from error
        return jsonify({"models": models})

    @app.post("/api/ai/chat")
    def api_ai_chat():
        payload = body()
        layout = payload.get("context", {}).get("layout", {})
        rows = int(layout.get("rows", payload.get("rows", 20)))
        cols = int(layout.get("cols", payload.get("cols", 20)))
        started = perf_counter()
        try:
            reply = ai_providers.chat(
                str(payload.get("provider", "")), str(payload.get("model", "")),
                payload.get("messages") or [], payload.get("context") or {}, rows, cols,
                api_key=payload.get("apiKey") or None, base_url=payload.get("baseUrl") or None,
            )
        except (URLError, OSError) as error:
            raise RuntimeError(f"Could not reach the model: {error}") from error
        return jsonify({"text": reply.text, "action": reply.action, "actions": getattr(reply, "actions", [reply.action] if reply.action else []), "errors": getattr(reply, "errors", []), "ms": round((perf_counter() - started) * 1000)})

    return app
