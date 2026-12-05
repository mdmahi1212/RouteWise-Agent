from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.services.fleet_controller import FleetController, _schedule_robot
from src.services.simulation_controller import RoutePlanningError
from src.storage.sqlite_repository import SQLiteRepository
from src.warehouse.graph import WarehouseGraph
from src.warehouse.grid import WarehouseGrid


class FleetTests(unittest.TestCase):
    def test_crossing_robot_waits_and_oncoming_robot_detours(self):
        graph = WarehouseGraph(WarehouseGrid(3, 3))
        crossing = ((0, 1), (1, 1), (2, 1))
        route = _schedule_robot(graph, (1, 0), [(1, 2)], [crossing])
        self.assertEqual(route, ((1, 0), (1, 0), (1, 1), (1, 2)))

        oncoming = ((1, 1), (1, 0))
        route = _schedule_robot(graph, (1, 0), [(1, 1)], [oncoming])
        self.assertEqual(len(route), 4)
        self.assertNotEqual(route[1], (1, 1))

    def test_three_robots_collect_assigned_pickups_once_and_return_home(self):
        grid = WarehouseGrid(8, 8)
        grid.set_start(0, 0)
        grid.set_robot_starts(((7, 7), (0, 7)))
        for item, row, col in (("A", 0, 0), ("B", 7, 6), ("C", 0, 5), ("D", 2, 1)):
            grid.add_pickup(item, row, col)
        controller = FleetController(grid)
        plan = controller.plan_route("dijkstra", optimize=True)
        self.assertCountEqual(plan["item_order"], ["A", "B", "C", "D"])
        self.assertEqual(sum(robot["steps"] for robot in plan["robots"]), plan["distance"])
        moves = 0
        for _ in range(plan["makespan"]):
            before = controller.positions
            after = controller.advance_robot()
            self.assertEqual(len(set(after)), 3)
            for index, (left, right) in enumerate(zip(before, after)):
                self.assertLessEqual(abs(left[0] - right[0]) + abs(left[1] - right[1]), 1)
                self.assertTrue(grid.is_walkable(*right))
                moves += left != right
                for other in range(index):
                    self.assertFalse(left == after[other] and right == before[other])
        self.assertEqual(moves, plan["distance"])
        self.assertEqual(controller.route_status, "completed")
        self.assertEqual(controller.positions, controller.homes)
        self.assertCountEqual(controller.collected_item_ids, ["A", "B", "C", "D"])
        self.assertFalse(grid.pickups)

    def test_blocked_pickup_replans_when_aisle_is_reopened(self):
        grid = WarehouseGrid(1, 6)
        grid.set_start(0, 0)
        grid.set_robot_starts(((0, 1),))
        grid.add_pickup("A", 0, 5)
        controller = FleetController(grid)
        controller.plan_route(optimize=True)
        with self.assertRaises(RoutePlanningError):
            controller.add_obstacle(0, 3)
        self.assertEqual(controller.route_status, "unreachable")
        result = controller.remove_obstacle(0, 3)
        self.assertTrue(result["optimized"])
        self.assertEqual(controller.route_status, "planned")

    def test_layout_round_trip_preserves_home_cells(self):
        grid = WarehouseGrid(4, 5)
        grid.set_start(1, 0)
        grid.set_robot_starts(((3, 4), (0, 4)))
        with TemporaryDirectory() as directory:
            repository = SQLiteRepository(Path(directory) / "fleet.db")
            repository.save_warehouse("fleet", grid)
            restored = repository.load_warehouse("fleet")
        self.assertEqual(restored.start, grid.start)
        self.assertEqual(restored.extra_robot_starts, grid.extra_robot_starts)
        with self.assertRaises(ValueError):
            restored.add_obstacle(3, 4)
