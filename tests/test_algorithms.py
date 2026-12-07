import unittest

from src.warehouse.grid import WarehouseGrid
from src.warehouse.graph import WarehouseGraph
from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.algorithms.astar import astar
from src.algorithms.nearest_neighbor import nearest_neighbor
from src.algorithms.two_opt import two_opt


class ShortestPathTests(unittest.TestCase):
    def setUp(self):
        self.grid = WarehouseGrid(5, 5)
        self.grid.set_start(0, 0)
        self.graph = WarehouseGraph(self.grid)
        self.goal = (4, 4)

    def test_bfs_finds_shortest_path(self):
        path, distance, explored = bfs(self.graph, (0, 0), self.goal)
        self.assertEqual(distance, 8)
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], self.goal)
        self.assertGreater(len(explored), 0)

    def test_dijkstra_and_astar_match_bfs(self):
        _, bfs_distance, _ = bfs(self.graph, (0, 0), self.goal)
        _, dijkstra_distance, _ = dijkstra(
            self.graph,
            (0, 0),
            self.goal,
        )
        _, astar_distance, _ = astar(self.graph, (0, 0), self.goal)

        self.assertEqual(dijkstra_distance, bfs_distance)
        self.assertEqual(astar_distance, bfs_distance)

    def test_unreachable_destination(self):
        for row in range(5):
            self.grid.add_obstacle(row, 2)

        graph = WarehouseGraph(self.grid)
        path, distance, _ = bfs(graph, (0, 0), (4, 4))
        self.assertIsNone(path)
        self.assertIsNone(distance)


class RouteTests(unittest.TestCase):
    def test_nearest_neighbor_visits_every_pickup_and_returns(self):
        grid = WarehouseGrid(5, 5)
        grid.set_start(0, 0)
        grid.add_pickup("A", 0, 4)
        grid.add_pickup("B", 4, 4)
        graph = WarehouseGraph(grid)

        order, distance, route = nearest_neighbor(
            graph,
            (0, 0),
            ["A", "B"],
            grid,
        )

        self.assertEqual(len(order), 2)
        self.assertIn("A", order)
        self.assertIn("B", order)
        self.assertGreater(distance, 0)
        self.assertEqual(route[0], (0, 0))
        self.assertEqual(route[-1], (0, 0))

    def test_two_opt_preserves_items_and_does_not_increase_distance(self):
        route = ["A", "B", "C"]
        positions = [("A", 1), ("B", 2), ("C", 3)]
        matrix = [
            [0, 1, 2, 3],
            [1, 0, 1, 2],
            [2, 1, 0, 1],
            [3, 2, 1, 0],
        ]

        improved, distance = two_opt(route, matrix, positions)

        self.assertEqual(sorted(improved), sorted(route))
        self.assertLessEqual(distance, 6)


if __name__ == "__main__":
    unittest.main()
