"""Repeatable pathfinding and pickup-route benchmark execution."""

import random
from dataclasses import dataclass
from time import perf_counter

from src.algorithms.astar import astar
from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.services.simulation_controller import SimulationController
from src.warehouse.graph import WarehouseGraph
from src.warehouse.grid import FREE, WarehouseGrid


@dataclass(frozen=True)
class BenchmarkScenario:
    name: str
    rows: int
    columns: int
    pickup_count: int
    obstacle_density: float = 0.0
    seed: int = 0


DEFAULT_SCENARIOS = (
    BenchmarkScenario("small", 10, 10, 3, 0.05, 11),
    BenchmarkScenario("medium", 20, 20, 5, 0.10, 22),
    BenchmarkScenario("large", 40, 40, 10, 0.12, 33),
    BenchmarkScenario("extended", 80, 80, 15, 0.10, 44),
    BenchmarkScenario("dynamic", 20, 20, 5, 0.20, 55),
)

PATHFINDERS = (
    ("bfs", bfs),
    ("dijkstra", dijkstra),
    ("astar", astar),
)


class BenchmarkRunner:
    """Runs comparable algorithm tests outside visualization and AI code."""

    def __init__(self, repository=None):
        self.repository = repository

    def run_scenario(self, scenario, repetitions=5):
        self._validate_scenario(scenario)
        if repetitions <= 0:
            raise ValueError("Repetitions must be positive.")

        grid = self._build_connected_grid(scenario)
        graph = WarehouseGraph(grid)
        start = grid.start
        goal = (grid.rows - 1, grid.columns - 1)
        records = []
        reference_distance = None

        for algorithm_name, algorithm in PATHFINDERS:
            elapsed_samples = []
            distance = None
            explored_count = None
            for _ in range(repetitions):
                started_at = perf_counter()
                path, measured_distance, explored = algorithm(
                    graph,
                    start,
                    goal,
                )
                elapsed_samples.append((perf_counter() - started_at) * 1000)
                if path is None:
                    raise RuntimeError(
                        scenario.name
                        + " scenario unexpectedly has no path for "
                        + algorithm_name
                        + "."
                    )
                if distance is not None and measured_distance != distance:
                    raise RuntimeError(
                        algorithm_name + " returned inconsistent distances."
                    )
                distance = measured_distance
                explored_count = len(explored)

            if reference_distance is None:
                reference_distance = distance
            elif distance != reference_distance:
                raise RuntimeError(
                    algorithm_name
                    + " disagrees with the shortest-path baseline."
                )

            records.append(
                self._create_record(
                    scenario,
                    algorithm_name,
                    repetitions,
                    sum(elapsed_samples) / repetitions,
                    distance,
                    explored_count,
                )
            )

        nearest_neighbor_result = self._run_pickup_route(
            grid,
            repetitions,
            optimize=False,
        )
        optimized_result = self._run_pickup_route(
            grid,
            repetitions,
            optimize=True,
        )
        if optimized_result["distance"] > nearest_neighbor_result["distance"]:
            raise RuntimeError("2-opt increased the Nearest Neighbor route distance.")

        records.append(
            self._create_record(
                scenario,
                "nearest_neighbor+astar",
                repetitions,
                nearest_neighbor_result["execution_time_ms"],
                nearest_neighbor_result["distance"],
                None,
            )
        )
        records.append(
            self._create_record(
                scenario,
                "nearest_neighbor+2opt+astar",
                repetitions,
                optimized_result["execution_time_ms"],
                optimized_result["distance"],
                None,
                optimized_result["improvement_percent"],
            )
        )

        if self.repository is not None:
            for record in records:
                self.repository.save_benchmark(
                    algorithm=record["algorithm"],
                    rows=record["rows"],
                    columns=record["columns"],
                    pickup_count=record["pickup_count"],
                    execution_time_ms=record["execution_time_ms"],
                    distance=record["distance"],
                    explored_nodes=record["explored_nodes"],
                    improvement_percent=record["improvement_percent"],
                    scenario_name=record["scenario_name"],
                    repetitions=record["repetitions"],
                )
        return records

    def run_suite(self, scenarios=None, repetitions=5):
        """Run scenarios sequentially and return all aggregate measurements."""
        selected_scenarios = DEFAULT_SCENARIOS if scenarios is None else scenarios
        results = []
        for scenario in selected_scenarios:
            results.extend(self.run_scenario(scenario, repetitions))
        return results

    def _run_pickup_route(self, grid, repetitions, optimize):
        elapsed_samples = []
        distance = None
        improvement_percent = 0.0

        for _ in range(repetitions):
            controller = SimulationController(grid, pathfinder="astar")
            result = controller.plan_route(optimize=optimize)
            if distance is not None and result["distance"] != distance:
                raise RuntimeError("Pickup route calculation was inconsistent.")
            distance = result["distance"]
            improvement_percent = result["improvement_percent"]
            elapsed_samples.append(result["duration_ms"])

        return {
            "execution_time_ms": sum(elapsed_samples) / repetitions,
            "distance": distance,
            "improvement_percent": improvement_percent if optimize else None,
        }

    def _create_record(
        self,
        scenario,
        algorithm,
        repetitions,
        execution_time_ms,
        distance,
        explored_nodes,
        improvement_percent=None,
    ):
        return {
            "scenario_name": scenario.name,
            "algorithm": algorithm,
            "rows": scenario.rows,
            "columns": scenario.columns,
            "pickup_count": scenario.pickup_count,
            "obstacle_density": scenario.obstacle_density,
            "repetitions": repetitions,
            "execution_time_ms": execution_time_ms,
            "distance": distance,
            "explored_nodes": explored_nodes,
            "improvement_percent": improvement_percent,
        }

    @staticmethod
    def _validate_scenario(scenario):
        if not isinstance(scenario, BenchmarkScenario):
            raise TypeError("scenario must be a BenchmarkScenario.")
        if not scenario.name.strip():
            raise ValueError("Scenario name cannot be empty.")
        if scenario.rows < 2 or scenario.columns < 2:
            raise ValueError("Scenario dimensions must be at least 2 x 2.")
        maximum_pickups = scenario.rows * scenario.columns - 2
        if scenario.pickup_count < 0 or scenario.pickup_count > maximum_pickups:
            raise ValueError("Pickup count is invalid for this grid size.")
        if not 0 <= scenario.obstacle_density < 1:
            raise ValueError("Obstacle density must be in the range [0, 1).")

    @classmethod
    def _build_connected_grid(cls, scenario):
        for attempt in range(10):
            random_source = random.Random(scenario.seed + attempt)
            grid = WarehouseGrid(scenario.rows, scenario.columns)
            grid.set_start(0, 0)
            goal = (scenario.rows - 1, scenario.columns - 1)

            pickup_candidates = [
                (row, column)
                for row in range(scenario.rows)
                for column in range(scenario.columns)
                if (row, column) != grid.start and (row, column) != goal
            ]
            pickup_coordinates = random_source.sample(
                pickup_candidates,
                scenario.pickup_count,
            )
            for index, (row, column) in enumerate(pickup_coordinates):
                grid.add_pickup("P" + str(index + 1), row, column)

            obstacle_candidates = [
                (row, column)
                for row in range(scenario.rows)
                for column in range(scenario.columns)
                if grid.cells[row][column] == FREE
                and (row, column) != goal
            ]
            obstacle_count = int(
                len(obstacle_candidates) * scenario.obstacle_density
            )
            for row, column in random_source.sample(
                obstacle_candidates,
                obstacle_count,
            ):
                grid.add_obstacle(row, column)

            graph = WarehouseGraph(grid)
            endpoints = [goal] + [
                (row, column)
                for _, row, column in grid.pickups
            ]
            if all(
                graph.cell_is_reachable(*grid.start, *endpoint)
                for endpoint in endpoints
            ):
                return grid

        raise RuntimeError(
            "Could not generate a connected warehouse for scenario "
            + scenario.name
            + " after 10 deterministic attempts."
        )
