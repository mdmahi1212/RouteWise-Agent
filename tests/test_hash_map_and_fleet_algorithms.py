import unittest

from src.algorithms.greedy_insertion import greedy_insertion
from src.algorithms.space_time_astar import space_time_astar
from src.data_structures.hash_map import HashMap
from src.warehouse.graph import WarehouseGraph
from src.warehouse.grid import WarehouseGrid


def manhattan(left, right):
    return abs(left[0] - right[0]) + abs(left[1] - right[1])


class HashMapTests(unittest.TestCase):
    def test_put_get_replace_and_missing(self):
        table = HashMap()
        table.put(7, "a")
        table.put(7, "b")
        self.assertEqual(table.get(7), "b")
        self.assertIsNone(table.get(8))
        self.assertEqual(len(table), 1)

    def test_resizes_and_keeps_every_entry(self):
        table = HashMap(capacity=2)
        for key in range(1000):
            table.put(key, key * key)
        self.assertEqual(len(table), 1000)
        self.assertLessEqual(table.load_factor(), 0.75)
        self.assertTrue(all(table.get(key) == key * key for key in range(1000)))

    def test_rejects_non_integer_keys(self):
        with self.assertRaises(TypeError):
            HashMap().put((1, 2), "x")


class GreedyInsertionTests(unittest.TestCase):
    def test_splits_far_apart_pickups_between_robots(self):
        starts = homes = [(0, 0), (9, 9)]
        targets = [("near-a", (1, 1)), ("near-b", (8, 8))]
        orders, lengths, unreachable = greedy_insertion(starts, homes, targets, manhattan)
        self.assertIsNone(unreachable)
        self.assertEqual(orders, [[0], [1]])
        self.assertEqual(lengths, [4, 4])

    def test_reports_unreachable_pickup(self):
        def blocked(left, right):
            return float("inf") if (5, 5) in (left, right) else manhattan(left, right)

        _, _, unreachable = greedy_insertion([(0, 0)], [(0, 0)], [("X", (5, 5))], blocked)
        self.assertEqual(unreachable, "X")


class SpaceTimeAStarTests(unittest.TestCase):
    def test_single_robot_without_reservations_takes_shortest_path(self):
        graph = WarehouseGraph(WarehouseGrid(4, 4))
        path = space_time_astar(graph, (0, 0), [(3, 3), (0, 0)], [])
        self.assertEqual(len(path) - 1, 12)
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (0, 0))


if __name__ == "__main__":
    unittest.main()
