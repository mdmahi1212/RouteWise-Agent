"""Pickup assignment and coordinated movement for two or three robots."""

from functools import lru_cache
from heapq import heappop, heappush
from itertools import permutations
from time import perf_counter

from src.algorithms.two_opt import two_opt
from src.services.simulation_controller import RoutePlanningError, SimulationController
from src.warehouse.graph import WarehouseGraph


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

        @lru_cache(maxsize=None)
        def distance(left, right):
            path, cost, _ = algorithm(graph, left, right)
            return cost if path is not None else float("inf")

        pickups = {item: (row, col) for item, row, col in self.grid.pickups}
        orders = [[] for _ in self.homes]
        lengths = [distance(position, home) for position, home in zip(self.positions, self.homes)]
        if float("inf") in lengths:
            self._planning_failed("A robot cannot reach its home cell.")
        # Insert each pickup where it increases the estimated finish time least.
        for item, target in pickups.items():
            choices = []
            for robot, order in enumerate(orders):
                stops = [self.positions[robot], *(pickups[key] for key in order), self.homes[robot]]
                other_finish = max(length for index, length in enumerate(lengths) if index != robot)
                for slot, (left, right) in enumerate(zip(stops, stops[1:])):
                    extra = distance(left, target) + distance(target, right) - distance(left, right)
                    finish = lengths[robot] + extra
                    choices.append((max(other_finish, finish), extra, finish, robot, slot))
            _, _, finish, robot, slot = min(choices)
            if finish == float("inf"):
                self._planning_failed(f"Pickup {item} is unreachable from every robot.")
            orders[robot].insert(slot, item)
            lengths[robot] = finish

        baseline = sum(lengths)
        if optimize:
            for robot, order in enumerate(orders):
                # The existing 2-opt expects a round trip. A synthetic endpoint
                # uses outgoing costs from the current cell and incoming costs to home.
                locations = [self.positions[robot], *(pickups[item] for item in order)]
                matrix = [[distance(left, right) for right in locations] for left in locations]
                for index, location in enumerate(locations[1:], 1):
                    matrix[index][0] = distance(location, self.homes[robot])
                if order:
                    orders[robot], lengths[robot] = two_opt(
                        order, matrix, [(item, index) for index, item in enumerate(order, 1)]
                    )

        waypoints = [
            [*(pickups[item] for item in order), self.homes[robot]]
            for robot, order in enumerate(orders)
        ]
        best = None
        ranking = sorted(range(len(self.homes)), key=lengths.__getitem__, reverse=True)
        for priority in permutations(ranking):
            scheduled = {}
            for robot in priority:
                path = _schedule_robot(graph, self.positions[robot], waypoints[robot], scheduled.values())
                if path is None:
                    break
                scheduled[robot] = path
            else:
                routes = tuple(scheduled[index] for index in range(len(self.homes)))
                score = (max(map(len, routes)) - 1, sum(map(_movement_steps, routes)))
                if best is None or score < best[0]:
                    best = score, routes
                if score == (max(lengths), sum(lengths)):
                    break
        if best is None:
            self._planning_failed(
                "No collision-free schedule was found. Try different robot starts or pickup locations."
            )

        (_, self.route_distance), self.routes = best
        self.orders = tuple(tuple(order) for order in orders)
        if self.makespan == 0 and pickups:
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
                {"robot": index, "pickups": list(order), "steps": _movement_steps(route),
                 "waits": len(route) - 1 - _movement_steps(route), "finish_tick": len(route) - 1}
                for index, (order, route) in enumerate(zip(orders, self.routes), 1)
            ],
        }

    def _planning_failed(self, message):
        self.reset_route("unreachable")
        raise RoutePlanningError(message)

    def advance_robot(self):
        if self.route_status not in ("planned", "running"):
            raise RuntimeError("There is no active planned route to advance.")
        tick = self.route_cursor + 1
        positions = tuple(route[min(tick, len(route) - 1)] for route in self.routes)
        if any(not self.grid.is_walkable(*cell) for cell in positions):
            self.reset_route("invalidated")
            raise RoutePlanningError("A scheduled cell is blocked. Plan the routes again.")
        for robot, (before, after) in enumerate(zip(self.positions, positions)):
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


def _movement_steps(route):
    return sum(left != right for left, right in zip(route, route[1:]))


def _manhattan(left, right):
    return abs(left[0] - right[0]) + abs(left[1] - right[1])


def _schedule_robot(graph, start, waypoints, reservations):
    """Plan through ordered stops in space and time around higher-priority robots."""
    reservations = tuple(reservations)
    horizon = max((len(path) - 1 for path in reservations), default=0)
    home = waypoints[-1]
    if any(path[-1] == home for path in reservations):
        return None
    home_clear = max(
        (tick + 1 for path in reservations for tick, cell in enumerate(path) if cell == home),
        default=0,
    )
    suffix_distance = [0] * len(waypoints)
    for index in range(len(waypoints) - 2, -1, -1):
        suffix_distance[index] = (
            _manhattan(waypoints[index], waypoints[index + 1]) + suffix_distance[index + 1]
        )

    def remaining_stops(cell, stop, tick):
        while stop < len(waypoints) and cell == waypoints[stop]:
            if stop == len(waypoints) - 1 and tick < home_clear:
                break
            stop += 1
        return stop

    def estimate(cell, stop):
        if stop == len(waypoints):
            return 0
        return _manhattan(cell, waypoints[stop]) + suffix_distance[stop]

    initial = (start, remaining_stops(start, 0, 0), 0)
    queue = [(estimate(start, initial[1]), 0, initial)]
    parents = {initial: None}
    earliest = {(start, initial[1], 0): 0}
    while queue:
        _, _, state = heappop(queue)
        cell, stop, tick = state
        if stop == len(waypoints):
            path = []
            while state is not None:
                path.append(state[0])
                state = parents[state]
            return tuple(reversed(path))

        next_tick = tick + 1
        current_reserved = [path[min(tick, len(path) - 1)] for path in reservations]
        next_reserved = [path[min(next_tick, len(path) - 1)] for path in reservations]
        neighbors = graph.neighbors(graph.coordinate_to_vertex(*cell))
        for candidate in [cell, *(graph.vertex_to_coordinate(vertex) for vertex in neighbors)]:
            if candidate in next_reserved or (candidate, cell) in zip(current_reserved, next_reserved):
                continue
            next_stop = remaining_stops(candidate, stop, next_tick)
            # After the last reservation moves, later arrivals cannot help.
            key = (candidate, next_stop, min(next_tick, horizon))
            if key in earliest and earliest[key] <= next_tick:
                continue
            earliest[key] = next_tick
            next_state = (candidate, next_stop, next_tick)
            parents[next_state] = state
            heappush(queue, (next_tick + estimate(candidate, next_stop), -next_tick, next_state))
    return None
