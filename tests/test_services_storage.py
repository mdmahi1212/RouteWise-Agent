import tempfile
import unittest
from pathlib import Path

from src.services.simulation_controller import (
    RoutePlanningError,
    SimulationController,
)
from src.storage.sqlite_repository import SQLiteRepository
from src.warehouse.grid import OBSTACLE, WarehouseGrid


class SimulationControllerTests(unittest.TestCase):
    def make_grid(self, rows=5, columns=5):
        grid = WarehouseGrid(rows, columns)
        grid.set_start(0, 0)
        grid.add_pickup("A", rows - 1, columns - 1)
        return grid

    def test_plans_moves_and_collects_pickup(self):
        controller = SimulationController(self.make_grid(), pathfinder="astar")
        result = controller.plan_route()

        self.assertEqual(result["status"], "planned")
        self.assertEqual(result["item_order"], ["A"])
        while controller.route_status in ("planned", "running"):
            controller.advance_robot()

        status = controller.get_status()
        self.assertEqual(status["robot_position"], (0, 0))
        self.assertEqual(status["collected_item_ids"], ["A"])
        self.assertEqual(status["remaining_item_ids"], [])
        self.assertEqual(status["route_status"], "completed")

    def test_obstacle_change_replans_and_reports_unreachable(self):
        grid = self.make_grid(1, 5)
        controller = SimulationController(grid)
        controller.plan_route()

        with self.assertRaises(RoutePlanningError):
            controller.add_obstacle(0, 2)

        self.assertEqual(grid.cells[0][2], OBSTACLE)
        self.assertEqual(controller.route_status, "unreachable")

        controller.remove_obstacle(0, 2)
        self.assertEqual(controller.route_status, "planned")

    def test_rejects_obstacle_under_robot(self):
        controller = SimulationController(self.make_grid())
        with self.assertRaises(ValueError):
            controller.add_obstacle(0, 0)

    def test_shelf_changes_replan_an_active_route(self):
        grid = self.make_grid(1, 5)
        controller = SimulationController(grid)
        controller.plan_route()

        with self.assertRaises(RoutePlanningError):
            controller.add_shelf(0, 2)
        self.assertEqual(controller.route_status, "unreachable")

        controller.remove_shelf(0, 2)
        self.assertEqual(controller.route_status, "planned")

    def test_planning_records_benchmark_when_repository_is_configured(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = SQLiteRepository(
                Path(temporary_directory) / "routewise.sqlite"
            )
            controller = SimulationController(
                self.make_grid(),
                repository=repository,
                pathfinder="bfs",
            )
            controller.plan_route()

            records = repository.list_benchmarks()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["algorithm"], "nearest_neighbor+bfs")
            self.assertEqual(records[0]["pickup_count"], 1)

    def test_optional_two_opt_optimization_preserves_route_cost(self):
        grid = WarehouseGrid(6, 6)
        grid.set_start(0, 0)
        grid.add_pickup("A", 0, 5)
        grid.add_pickup("B", 5, 5)
        grid.add_pickup("C", 5, 0)
        controller = SimulationController(grid)

        result = controller.plan_route(optimize=True)

        self.assertTrue(result["optimized"])
        self.assertLessEqual(result["distance"], 20)
        self.assertEqual(set(result["item_order"]), {"A", "B", "C"})


class SQLiteRepositoryTests(unittest.TestCase):
    def test_warehouse_round_trip_and_upsert(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = SQLiteRepository(
                Path(temporary_directory) / "routewise.sqlite"
            )
            grid = WarehouseGrid(4, 5)
            grid.set_start(0, 0)
            grid.add_pickup("box-1", 2, 3)
            grid.add_obstacle(1, 1)
            repository.save_warehouse("demo", grid)

            restored = repository.load_warehouse("demo")
            self.assertEqual(restored.rows, 4)
            self.assertEqual(restored.columns, 5)
            self.assertEqual(restored.start, (0, 0))
            self.assertEqual(restored.pickups, [("box-1", 2, 3)])
            self.assertEqual(restored.cells[1][1], OBSTACLE)
            self.assertEqual(repository.list_warehouses(), ["demo"])

            restored.remove_obstacle(1, 1)
            repository.save_warehouse("demo", restored)
            self.assertEqual(
                repository.load_warehouse("demo").cells[1][1],
                0,
            )

    def test_benchmark_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = SQLiteRepository(
                Path(temporary_directory) / "routewise.sqlite"
            )
            repository.save_benchmark(
                algorithm="nearest_neighbor+astar",
                rows=20,
                columns=20,
                pickup_count=3,
                execution_time_ms=1.25,
                distance=42,
                explored_nodes=17,
            )

            records = repository.list_benchmarks()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["algorithm"], "nearest_neighbor+astar")
            self.assertEqual(records[0]["distance"], 42)
            self.assertEqual(records[0]["explored_nodes"], 17)


if __name__ == "__main__":
    unittest.main()
