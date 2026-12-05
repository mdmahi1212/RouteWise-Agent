"""Coordinates warehouse routes, robot movement, and dynamic replanning."""

from time import perf_counter

from src.algorithms.astar import astar
from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.algorithms.nearest_neighbor import nearest_neighbor
from src.algorithms.two_opt import two_opt
from src.warehouse.graph import WarehouseGraph


class RoutePlanningError(RuntimeError):
    """Raised when a valid route cannot be constructed."""


class SimulationController:
    """Owns the live simulation state and coordinates algorithm calls."""

    def __init__(self, grid, repository=None, pathfinder="astar"):
        if grid.start is None:
            raise ValueError("The warehouse must have a start location.")
        self.grid = grid
        self.repository = repository
        self.pathfinder = self._validate_pathfinder(pathfinder)
        self.robot_position = grid.start
        self.collected_item_ids = []
        self.route = [self.robot_position]
        self.route_cursor = 0
        self.route_distance = 0
        self.route_status = "not_planned"
        self.last_plan_duration_ms = None
        self._optimize = False

    def reset_route(self, status="not_planned"):
        self.route = [self.robot_position]
        self.route_cursor = 0
        self.route_distance = 0
        self.route_status = status

    def plan_route(self, pathfinder=None, optimize=False):
        """Plan a pickup tour from the robot's current position and return to it."""
        if pathfinder is not None:
            self.pathfinder = self._validate_pathfinder(pathfinder)
        self._optimize = optimize

        graph = WarehouseGraph(self.grid)
        item_ids = [item_id for item_id, _, _ in self.grid.pickups]
        started_at = perf_counter()
        order, distance, route = nearest_neighbor(
            graph,
            self.robot_position,
            item_ids,
            self.grid,
            self.pathfinder,
        )
        initial_distance = distance
        improvement_percent = 0.0
        did_optimize = route is not None and optimize and len(order) > 1
        if did_optimize:
            order, distance, route = self._optimize_route(
                graph,
                order,
                distance,
            )
            if initial_distance > 0:
                improvement_percent = (
                    (initial_distance - distance) / initial_distance * 100
                )
        self.last_plan_duration_ms = (perf_counter() - started_at) * 1000

        if route is None:
            self.route = []
            self.route_cursor = 0
            self.route_distance = float("inf")
            self.route_status = "unreachable"
            raise RoutePlanningError(
                "At least one remaining pickup or the return trip is unreachable."
            )

        if len(route) == 1 and item_ids:
            route = route + route
        self.route = route
        self.route_cursor = 0
        self.route_distance = distance
        self.route_status = "planned" if len(route) > 1 else "completed"
        self._record_benchmark(
            len(item_ids),
            did_optimize,
            improvement_percent,
        )
        return {
            "item_order": order,
            "distance": distance,
            "route": list(route),
            "duration_ms": self.last_plan_duration_ms,
            "status": self.route_status,
            "optimized": did_optimize,
            "improvement_percent": improvement_percent,
        }

    def advance_robot(self):
        """Move one cell along the current route and collect an item if present."""
        if self.route_status not in ("planned", "running"):
            raise RuntimeError("There is no active planned route to advance.")
        if self.route_cursor >= len(self.route) - 1:
            self.route_status = "completed"
            raise RuntimeError("The planned route has already finished.")

        next_position = self.route[self.route_cursor + 1]
        graph = WarehouseGraph(self.grid)
        current_vertex = graph.coordinate_to_vertex(*self.robot_position)
        next_vertex = graph.coordinate_to_vertex(*next_position)
        if (
            not self.grid.is_walkable(*next_position)
            or (next_vertex != current_vertex and next_vertex not in graph.neighbors(current_vertex))
        ):
            self.route = []
            self.route_cursor = 0
            self.route_status = "invalidated"
            raise RoutePlanningError(
                "The next route step is no longer traversable; replan the route."
            )

        self.robot_position = next_position
        self.route_cursor += 1
        self._collect_pickup_at(self.robot_position)

        if self.route_cursor == len(self.route) - 1:
            self.route_status = "completed"
        else:
            self.route_status = "running"
        return self.robot_position

    def add_obstacle(self, row, column):
        """Add a blocked cell and replan an active route."""
        if self.robot_position == (row, column):
            raise ValueError("An obstacle cannot be placed under the robot.")
        self.grid.add_obstacle(row, column)
        return self._replan_if_route_active()

    def remove_obstacle(self, row, column):
        """Remove a blocked cell and replan an active route."""
        self.grid.remove_obstacle(row, column)
        return self._replan_if_route_active(include_unreachable=True)

    def add_shelf(self, row, column):
        """Place a shelf and replan an active route."""
        if self.robot_position == (row, column):
            raise ValueError("A shelf cannot be placed under the robot.")
        self.grid.add_shelf(row, column)
        return self._replan_if_route_active()

    def remove_shelf(self, row, column):
        """Remove a shelf and replan an active route."""
        self.grid.remove_shelf(row, column)
        return self._replan_if_route_active(include_unreachable=True)

    def get_status(self):
        """Return a snapshot of the current simulation state."""
        return {
            "robot_position": self.robot_position,
            "collected_item_ids": list(self.collected_item_ids),
            "remaining_item_ids": [
                item_id for item_id, _, _ in self.grid.pickups
            ],
            "route": list(self.route),
            "route_cursor": self.route_cursor,
            "route_distance": self.route_distance,
            "route_status": self.route_status,
            "pathfinder": self.pathfinder,
            "last_plan_duration_ms": self.last_plan_duration_ms,
        }

    def _collect_pickup_at(self, coordinate):
        for item_id, row, column in self.grid.pickups:
            if (row, column) == coordinate:
                self.grid.remove_pickup(item_id)
                self.collected_item_ids.append(item_id)
                return

    def _replan_if_route_active(self, include_unreachable=False):
        active_statuses = ["planned", "running"]
        if include_unreachable:
            active_statuses.extend(["unreachable", "invalidated"])
        if self.route_status in active_statuses:
            return self.plan_route(optimize=self._optimize)
        return None

    def _optimize_route(self, graph, item_order, initial_distance):
        item_positions = [
            (item_id, index + 1)
            for index, item_id in enumerate(item_order)
        ]
        locations = [self.robot_position] + [
            self.grid.get_pickup_coordinate(item_id)
            for item_id in item_order
        ]
        distance_matrix = [
            [0 for _ in locations]
            for _ in locations
        ]
        algorithm = self._algorithm_function()

        for left in range(len(locations)):
            for right in range(left + 1, len(locations)):
                _, distance, _ = algorithm(
                    graph,
                    locations[left],
                    locations[right],
                )
                if distance == float("inf") or distance is None:
                    return item_order, float("inf"), None
                distance_matrix[left][right] = distance
                distance_matrix[right][left] = distance

        optimized_order, optimized_distance = two_opt(
            item_order,
            distance_matrix,
            item_positions,
        )
        optimized_route = [self.robot_position]
        current_position = self.robot_position
        for item_id in optimized_order:
            target = self.grid.get_pickup_coordinate(item_id)
            path, _, _ = algorithm(graph, current_position, target)
            if path is None:
                return item_order, float("inf"), None
            optimized_route.extend(path[1:])
            current_position = target

        return_path, _, _ = algorithm(
            graph,
            current_position,
            self.robot_position,
        )
        if return_path is None:
            return item_order, float("inf"), None
        optimized_route.extend(return_path[1:])
        if optimized_distance > initial_distance:
            raise RuntimeError("2-opt returned a route longer than its input.")
        return optimized_order, optimized_distance, optimized_route

    def _algorithm_function(self):
        if self.pathfinder == "bfs":
            return bfs
        if self.pathfinder == "dijkstra":
            return dijkstra
        return astar

    def _record_benchmark(
        self,
        pickup_count,
        optimized,
        improvement_percent,
    ):
        if self.repository is None:
            return
        self.repository.save_benchmark(
            algorithm=(
                "nearest_neighbor+2opt+" + self.pathfinder
                if optimized
                else "nearest_neighbor+" + self.pathfinder
            ),
            rows=self.grid.rows,
            columns=self.grid.columns,
            pickup_count=pickup_count,
            execution_time_ms=self.last_plan_duration_ms,
            distance=self.route_distance,
            explored_nodes=None,
            improvement_percent=improvement_percent if optimized else None,
        )

    @staticmethod
    def _validate_pathfinder(pathfinder):
        normalized = pathfinder.lower()
        if normalized not in ("bfs", "dijkstra", "astar"):
            raise ValueError("Pathfinder must be 'bfs', 'dijkstra', or 'astar'.")
        return normalized
