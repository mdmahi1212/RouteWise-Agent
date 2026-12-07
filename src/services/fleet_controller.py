"""Pickup assignment and coordinated movement for one to three robots.

The algorithms live in src/algorithms (greedy_insertion, two_opt and
space_time_astar); this controller only wires them together.
"""

from time import perf_counter

from src.algorithms.greedy_insertion import greedy_insertion
from src.algorithms.space_time_astar import space_time_astar
from src.algorithms.two_opt import two_opt
from src.data_structures.hash_map import HashMap
from src.services.simulation_controller import RoutePlanningError, SimulationController
from src.warehouse.graph import WarehouseGraph

INFINITY = float("inf")

# Kept for existing imports and tests.
_schedule_robot = space_time_astar


class FleetController(SimulationController):
    def __init__(self, grid, repository=None):
        super().__init__(grid, repository)
        self.homes = (grid.start,) + grid.extra_robot_starts
        self.positions = self.homes
        self.routes = tuple((home,) for home in self.homes)
        self.orders = tuple(() for _ in self.homes)

    @property
    def makespan(self):
        return max(len(route) for route in self.routes) - 1

    def reset_route(self, status="not_planned"):
        self.routes = tuple((position,) for position in self.positions)
        self.orders = tuple(() for _ in self.positions)
        self.route_cursor = 0
        self.route_distance = 0
        self.route_status = status

    def plan_route(self, pathfinder=None, optimize=False):
        if pathfinder is not None:
            self.pathfinder = self._validate_pathfinder(pathfinder)
        self._optimize = optimize
        started_at = perf_counter()
        graph = WarehouseGraph(self.grid)
        algorithm = self._algorithm_function()
        vertex_count = graph.vertex_count
        cache = HashMap()

        def distance(left, right):
            key = (
                graph.coordinate_to_vertex(left[0], left[1]) * vertex_count
                + graph.coordinate_to_vertex(right[0], right[1])
            )
            known = cache.get(key)
            if known is None:
                path, cost, _ = algorithm(graph, left, right)
                known = cost if path is not None else INFINITY
                cache.put(key, known)
            return known

        targets = [(item, (row, col)) for item, row, col in self.grid.pickups]
        robot_count = len(self.homes)
        for robot in range(robot_count):
            if distance(self.positions[robot], self.homes[robot]) == INFINITY:
                self._planning_failed("A robot cannot reach its home cell.")

        # 1. Assign pickups to robots.
        index_orders, lengths, unreachable = greedy_insertion(
            self.positions, self.homes, targets, distance
        )
        if unreachable is not None:
            self._planning_failed(f"Pickup {unreachable} is unreachable from every robot.")
        orders = [[targets[index][0] for index in order] for order in index_orders]

        # 2. Optionally improve each robot's visiting order with 2-opt.
        baseline = sum(lengths)
        if optimize:
            for robot in range(robot_count):
                order = orders[robot]
                if not order:
                    continue
                # 2-opt expects a round trip. Row/column 0 is the start cell,
                # and entries back to 0 use the distance to the robot's home.
                locations = [self.positions[robot]] + [self._target_cell(targets, item) for item in order]
                matrix = [[distance(left, right) for right in locations] for left in locations]
                for index in range(1, len(locations)):
                    matrix[index][0] = distance(locations[index], self.homes[robot])
                positions = [(order[index], index + 1) for index in range(len(order))]
                orders[robot], lengths[robot] = two_opt(order, matrix, positions)

        # 3. Turn tours into collision-free, tick-by-tick paths.
        waypoints = []
        for robot in range(robot_count):
            stops = [self._target_cell(targets, item) for item in orders[robot]]
            stops.append(self.homes[robot])
            waypoints.append(stops)

        ranking = _rank_longest_first(lengths)
        best_score = None
        best_routes = None
        for priority in _orderings(ranking):
            scheduled = [None] * robot_count
            feasible = True
            for robot in priority:
                reserved = [path for path in scheduled if path is not None]
                path = space_time_astar(graph, self.positions[robot], waypoints[robot], reserved)
                if path is None:
                    feasible = False
                    break
                scheduled[robot] = path
            if not feasible:
                continue
            routes = tuple(scheduled)
            score = (
                max(len(route) for route in routes) - 1,
                sum(_movement_steps(route) for route in routes),
            )
            if best_score is None or score < best_score:
                best_score, best_routes = score, routes
            if score == (max(lengths), sum(lengths)):
                break
        if best_routes is None:
            self._planning_failed(
                "No collision-free schedule was found. Try different robot starts or pickup locations."
            )

        self.route_distance = best_score[1]
        self.routes = best_routes
        self.orders = tuple(tuple(order) for order in orders)
        if self.makespan == 0 and targets:
            # Allow playback to collect an item already beneath a robot.
            self.routes = tuple(route + route for route in self.routes)
        self.route_cursor = 0
        self.route_status = "planned" if self.makespan else "completed"
        self.last_plan_duration_ms = (perf_counter() - started_at) * 1000
        return {
            "item_order": [item for order in orders for item in order],
            "distance": self.route_distance,
            "duration_ms": self.last_plan_duration_ms,
            "status": self.route_status,
            "optimized": optimize,
            "improvement_percent": (baseline - sum(lengths)) / baseline * 100 if baseline else 0,
            "makespan": self.makespan,
            "robots": [
                {
                    "robot": robot + 1,
                    "pickups": list(orders[robot]),
                    "steps": _movement_steps(self.routes[robot]),
                    "waits": len(self.routes[robot]) - 1 - _movement_steps(self.routes[robot]),
                    "finish_tick": len(self.routes[robot]) - 1,
                }
                for robot in range(robot_count)
            ],
        }

    def _planning_failed(self, message):
        self.reset_route("unreachable")
        raise RoutePlanningError(message)

    @staticmethod
    def _target_cell(targets, item_id):
        for existing, cell in targets:
            if existing == item_id:
                return cell
        raise KeyError("Unknown pickup item ID: " + str(item_id))

    def advance_robot(self):
        if self.route_status not in ("planned", "running"):
            raise RuntimeError("There is no active planned route to advance.")
        tick = self.route_cursor + 1
        positions = tuple(route[min(tick, len(route) - 1)] for route in self.routes)
        if any(not self.grid.is_walkable(*cell) for cell in positions):
            self.reset_route("invalidated")
            raise RoutePlanningError("A scheduled cell is blocked. Plan the routes again.")
        for robot in range(len(positions)):
            before, after = self.positions[robot], positions[robot]
            owned = self.orders[robot]
            for item, row, col in list(self.grid.pickups):
                if item in owned and ((row, col) == before or (row, col) == after):
                    self.grid.remove_pickup(item)
                    self.collected_item_ids.append(item)
        self.positions = positions
        self.robot_position = positions[0]
        self.route_cursor = tick
        self.route_status = "completed" if tick == self.makespan else "running"
        return positions

    def get_status(self):
        status = super().get_status()
        status.pop("route")
        status["robot_positions"] = self.positions
        status["makespan"] = self.makespan
        return status

    def add_obstacle(self, row, column):
        self._check_unoccupied(row, column)
        return super().add_obstacle(row, column)

    def add_shelf(self, row, column):
        self._check_unoccupied(row, column)
        return super().add_shelf(row, column)

    def _check_unoccupied(self, row, column):
        if (row, column) in self.positions:
            raise ValueError("A blocked cell cannot be placed under a robot.")


def _rank_longest_first(lengths):
    """Robot indices ordered by tour length, longest first (insertion sort)."""
    ranking = []
    for robot in range(len(lengths)):
        position = len(ranking)
        while position > 0 and lengths[ranking[position - 1]] < lengths[robot]:
            position -= 1
        ranking.insert(position, robot)
    return ranking


def _orderings(items):
    """Every ordering of items (at most 3! = 6 for this fleet)."""
    if len(items) <= 1:
        return [list(items)]
    result = []
    for index in range(len(items)):
        rest = items[:index] + items[index + 1:]
        for tail in _orderings(rest):
            result.append([items[index]] + tail)
    return result


def _movement_steps(route):
    steps = 0
    for index in range(len(route) - 1):
        if route[index] != route[index + 1]:
            steps += 1
    return steps
