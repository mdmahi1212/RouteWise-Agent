import unittest

from src.warehouse.grid import (
    FREE,
    OBSTACLE,
    PICKUP,
    START,
    WarehouseGrid,
)
from src.warehouse.graph import WarehouseGraph


class WarehouseGridTests(unittest.TestCase):
    def test_default_grid_has_correct_dimensions(self):
        grid = WarehouseGrid()
        self.assertEqual(grid.rows, 20)
        self.assertEqual(grid.columns, 20)
        self.assertEqual(len(grid.cells), 20)
        self.assertEqual(len(grid.cells[0]), 20)
        self.assertEqual(grid.cells[0][0], FREE)

    def test_start_and_pickup_validation(self):
        grid = WarehouseGrid(5, 5)
        grid.set_start(0, 0)
        grid.add_pickup("A", 2, 2)

        self.assertEqual(grid.start, (0, 0))
        self.assertEqual(grid.cells[0][0], START)
        self.assertEqual(grid.cells[2][2], PICKUP)
        self.assertEqual(grid.get_pickup_coordinate("A"), (2, 2))

    def test_obstacle_prevents_access(self):
        grid = WarehouseGrid(5, 5)
        grid.add_obstacle(1, 1)

        self.assertFalse(grid.is_walkable(1, 1))
        self.assertEqual(grid.cells[1][1], OBSTACLE)

    def test_shelf_blocks_movement_and_cannot_cover_pickup(self):
        grid = WarehouseGrid(5, 5)
        grid.set_start(0, 0)
        grid.add_pickup("A", 2, 2)
        grid.add_shelf(1, 1)

        self.assertFalse(grid.is_walkable(1, 1))
        with self.assertRaises(ValueError):
            grid.add_shelf(2, 2)
        grid.remove_shelf(1, 1)
        self.assertTrue(grid.is_walkable(1, 1))

    def test_invalid_coordinate_is_rejected(self):
        grid = WarehouseGrid(5, 5)
        with self.assertRaises(ValueError):
            grid.set_start(-1, 0)
        with self.assertRaises(ValueError):
            grid.add_obstacle(5, 5)


class WarehouseGraphTests(unittest.TestCase):
    def test_vertex_conversion(self):
        grid = WarehouseGrid(5, 7)
        graph = WarehouseGraph(grid)

        self.assertEqual(graph.coordinate_to_vertex(3, 4), 25)
        self.assertEqual(graph.vertex_to_coordinate(25), (3, 4))

    def test_neighbors_use_four_directions(self):
        grid = WarehouseGrid(3, 3)
        graph = WarehouseGraph(grid)

        neighbors = graph.neighbors(graph.coordinate_to_vertex(1, 1))
        self.assertEqual(sorted(neighbors), [1, 3, 5, 7])

    def test_neighbors_avoid_obstacles(self):
        grid = WarehouseGrid(3, 3)
        grid.add_obstacle(0, 1)
        graph = WarehouseGraph(grid)

        neighbors = graph.neighbors(graph.coordinate_to_vertex(0, 0))
        self.assertNotIn(graph.coordinate_to_vertex(0, 1), neighbors)
        self.assertIn(graph.coordinate_to_vertex(1, 0), neighbors)

    def test_reachability_detects_blocked_destination(self):
        grid = WarehouseGrid(3, 3)
        grid.add_obstacle(0, 1)
        grid.add_obstacle(1, 1)
        grid.add_obstacle(2, 1)
        graph = WarehouseGraph(grid)

        self.assertFalse(graph.cell_is_reachable(0, 0, 0, 2))


if __name__ == "__main__":
    unittest.main()
