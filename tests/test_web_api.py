import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from web.server import create_app

LAYOUT = {
    "rows": 8,
    "cols": 8,
    "shelves": [[2, 3], [3, 3], [4, 3], [5, 3]],
    "obstacles": [[6, 6]],
    "pickups": [{"id": "A", "r": 1, "c": 6}, {"id": "B", "r": 7, "c": 1}],
    "homes": [[0, 0]],
}


class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        app = create_app(Path(self.directory.name) / "test.db")
        self.client = app.test_client()

    def tearDown(self):
        self.directory.cleanup()

    def test_single_robot_plan_visits_pickups_and_returns_home(self):
        response = self.client.post("/api/plan", json={"layout": LAYOUT, "algorithm": "astar"})
        self.assertEqual(response.status_code, 200)
        robot = response.get_json()["robots"][0]
        self.assertEqual(robot["route"][0], [0, 0])
        self.assertEqual(robot["route"][-1], [0, 0])
        self.assertIn([1, 6], robot["route"])
        self.assertIn([7, 1], robot["route"])
        self.assertNotIn([3, 3], robot["route"])

    def test_replan_from_mid_route_ends_at_home(self):
        layout = dict(LAYOUT, positions=[[4, 5]])
        robot = self.client.post("/api/plan", json={"layout": layout}).get_json()["robots"][0]
        self.assertEqual(robot["route"][0], [4, 5])
        self.assertEqual(robot["route"][-1], [0, 0])

    def test_fleet_plan_returns_one_route_per_robot(self):
        layout = dict(LAYOUT, homes=[[0, 0], [7, 7]])
        data = self.client.post("/api/plan", json={"layout": layout, "optimize": True}).get_json()
        self.assertEqual(len(data["robots"]), 2)
        self.assertCountEqual(data["item_order"], ["A", "B"])

    def test_unreachable_pickup_returns_422(self):
        layout = dict(LAYOUT, obstacles=[[0, 6], [1, 5], [2, 6], [1, 7]])
        response = self.client.post("/api/plan", json={"layout": layout})
        self.assertEqual(response.status_code, 422)
        self.assertIn("unreachable", response.get_json()["error"])

    def test_search_and_compare_agree_on_distance(self):
        request = {"layout": LAYOUT, "start": [0, 0], "goal": [7, 7]}
        compared = self.client.post("/api/compare", json=request).get_json()
        distances = {row["distance"] for row in compared["searches"]}
        self.assertEqual(len(distances), 1)
        found = self.client.post("/api/search", json=dict(request, algorithm="bfs")).get_json()
        self.assertEqual(found["distance"], distances.pop())
        self.assertEqual(found["path"][0], [0, 0])

    def test_invalid_layout_is_rejected(self):
        layout = dict(LAYOUT, obstacles=[[0, 0]])
        self.assertEqual(self.client.post("/api/plan", json={"layout": layout}).status_code, 400)

    def test_layout_save_and_load_round_trip(self):
        self.client.post("/api/layouts", json={"name": "demo", "layout": LAYOUT})
        self.assertEqual(self.client.get("/api/layouts").get_json(), ["demo"])
        loaded = self.client.get("/api/layouts/demo").get_json()
        self.assertCountEqual(loaded["shelves"], LAYOUT["shelves"])
        self.assertEqual(loaded["homes"], [[0, 0]])


if __name__ == "__main__":
    unittest.main()
