import unittest

from src.visualization.warehouse_3d_view import create_warehouse_3d_figure
from src.visualization.warehouse_view import create_warehouse_figure
from src.warehouse.grid import WarehouseGrid


class WarehouseVisualizationTests(unittest.TestCase):
    def setUp(self):
        self.grid = WarehouseGrid(4, 4)
        self.grid.set_start(0, 0)
        self.grid.add_shelf(1, 1)
        self.grid.add_obstacle(2, 2)
        self.grid.add_pickup("P1", 3, 3)
        self.route = [(0, 0), (0, 1), (1, 1), (2, 1), (3, 1), (3, 2), (3, 3), (0, 0)]

    def test_3d_figure_includes_robot_shelves_pickups_and_route(self):
        figure = create_warehouse_3d_figure(
            self.grid,
            robot_position=(0, 1),
            route=self.route,
            route_cursor=1,
        )
        trace_names = [trace.name for trace in figure.data]

        self.assertIn("Robot", trace_names)
        self.assertIn("Shelves and obstacles", trace_names)
        self.assertIn("Pickups", trace_names)
        self.assertIn("Completed path", trace_names)
        self.assertIn("Planned path", trace_names)

    def test_2d_figure_uses_fixed_cell_color_range_and_robot_overlay(self):
        figure = create_warehouse_figure(
            self.grid,
            robot_position=(0, 1),
            route=self.route,
            route_cursor=1,
        )

        self.assertEqual(figure.data[0].zmin, -0.5)
        self.assertEqual(figure.data[0].zmax, 4.5)
        self.assertIn("Robot", [trace.name for trace in figure.data])


if __name__ == "__main__":
    unittest.main()
