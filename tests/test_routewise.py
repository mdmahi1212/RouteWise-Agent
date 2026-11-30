import unittest
from routewise.structures import FIFOQueue, BinaryMinHeap
from routewise.algorithms import find_path, optimize_order, route_cost
from routewise.simulator import Simulator
from routewise.warehouse import demo
from app import create_app


class StructureTests(unittest.TestCase):
    def test_queue_fifo(self):
        q = FIFOQueue(); [q.push(x) for x in (1, 2, 3)]
        self.assertEqual([q.pop(), q.pop(), q.pop()], [1, 2, 3])

    def test_heap_order_and_ties(self):
        h = BinaryMinHeap(); h.push(2, 'a'); h.push(1, 'b'); h.push(1, 'c')
        self.assertEqual([h.pop()[1], h.pop()[1], h.pop()[1]], ['b', 'c', 'a'])


class AlgorithmTests(unittest.TestCase):
    def setUp(self):
        self.blocked = [[False]*5 for _ in range(5)]
        self.costs = [[1]*5 for _ in range(5)]

    def test_bfs_shortest_and_edge_cases(self):
        self.blocked[1][0] = True
        r = find_path(self.blocked, self.costs, (0, 0), (2, 0), 'bfs')
        self.assertEqual(r['steps'], 4)
        self.assertTrue(find_path(self.blocked, self.costs, (0, 0), (0, 0))['found'])
        self.blocked[0][0] = True
        self.assertFalse(find_path(self.blocked, self.costs, (0, 0), (0, 1))['found'])

    def test_weighted_detour_and_astar(self):
        for c in range(1, 4): self.costs[2][c] = 9
        d = find_path(self.blocked, self.costs, (2, 0), (2, 4), 'dijkstra')
        a = find_path(self.blocked, self.costs, (2, 0), (2, 4), 'astar')
        self.assertGreater(d['steps'], 4)
        self.assertEqual(d['cost'], a['cost'])

    def test_unreachable(self):
        for r in range(5): self.blocked[r][2] = True
        self.assertFalse(find_path(self.blocked, self.costs, (0, 0), (0, 4))['found'])

    def test_optimizer_visits_products_and_nonincreasing(self):
        products = [(0, 4), (4, 0), (4, 4)]
        order, cost = optimize_order(self.blocked, self.costs, (0, 0), products, (0, 0))
        self.assertEqual(set(order), set(products))
        self.assertLessEqual(cost, route_cost(self.blocked, self.costs, [(0, 0)] + order + [(0, 0)]))


class SimulationTests(unittest.TestCase):
    def test_complete_run_and_dynamic_replan(self):
        sim = Simulator()
        sim.map['products'] = [(1, 1)]
        sim.start('astar', 'fixed')
        sim.tick(); sim.tick(); sim.tick()
        self.assertEqual(sim.robot, (7, 1))
        sim.obstacle(6, 1)
        self.assertGreater(sim.replans, 0)
        self.assertEqual(sim.route[0], sim.robot)
        for _ in range(1000):
            if sim.status != 'running': break
            sim.tick()
        self.assertEqual(sim.status, 'completed')
        self.assertEqual(sim.collected, [(1, 1)])

    def test_unreachable_stops_safely(self):
        sim = Simulator(); m = sim.map
        for r in range(m['height']): m['blocked'][r][2] = True
        sim.map['home'] = (0, 0); sim.robot = (0, 0); sim.map['products'] = [(0, 4)]
        self.assertFalse(sim.start('astar', 'fixed'))
        self.assertEqual(sim.status, 'unreachable')

    def test_dynamic_obstacle_can_be_removed_and_pause_is_preserved(self):
        sim = Simulator(); sim.start('astar', 'fixed'); sim.status = 'paused'
        sim.obstacle(0, 0)
        self.assertTrue(sim.map['dynamic'][0][0])
        self.assertEqual(sim.status, 'paused')
        sim.obstacle(0, 0, False)
        self.assertFalse(sim.map['blocked'][0][0])
        self.assertFalse(sim.map['dynamic'][0][0])
        self.assertEqual(sim.status, 'paused')

    def test_api_validation(self):
        client = create_app().test_client()
        r = client.post('/api/configure', json={'width': 3, 'height': 3, 'home': [0, 0], 'products': [[4, 0]]})
        self.assertEqual(r.status_code, 400)

    def test_empty_grid_benchmark(self):
        client = create_app().test_client()
        config = {'width': 3, 'height': 3, 'home': [2, 0], 'products': []}
        self.assertEqual(client.post('/api/configure', json=config).status_code, 200)
        result = client.post('/api/benchmark')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json['benchmark']), 7)


if __name__ == '__main__': unittest.main()
