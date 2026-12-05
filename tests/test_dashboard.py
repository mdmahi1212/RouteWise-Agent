import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.services.simulation_controller import SimulationController
from src.warehouse.grid import WarehouseGrid
from ui.dashboard import _prepare_uploaded_images


class DashboardImageUploadTests(unittest.TestCase):
    def test_dashboard_explains_local_ollama_setup(self):
        with patch.dict(os.environ):
            os.environ.pop("ROUTEWISE_AI_PROVIDER", None)
            app_path = Path(__file__).resolve().parents[1] / "app.py"
            app = AppTest.from_file(str(app_path), default_timeout=30).run()

            captions = [caption.proto.body for caption in app.caption]
            self.assertTrue(
                any("local Ollama" in caption for caption in captions)
            )
            self.assertFalse(app.exception)

    def test_prepares_supported_image_uploads(self):
        uploaded_file = SimpleNamespace(
            name="warehouse.png",
            type="image/png",
            getvalue=lambda: b"image-bytes",
        )

        images = _prepare_uploaded_images([uploaded_file])

        self.assertEqual(len(images), 1)
        self.assertEqual(images[0].name, "warehouse.png")
        self.assertEqual(images[0].mime_type, "image/png")
        self.assertEqual(images[0].data, b"image-bytes")

    def test_rejects_too_many_image_uploads(self):
        uploaded_files = [
            SimpleNamespace(
                name=f"image-{index}.png",
                type="image/png",
                getvalue=lambda: b"image-bytes",
            )
            for index in range(4)
        ]

        with self.assertRaisesRegex(ValueError, "no more than 3"):
            _prepare_uploaded_images(uploaded_files)


class DashboardSimulationTests(unittest.TestCase):
    def test_run_simulation_button_completes_the_planned_route(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_path), default_timeout=20).run()

        grid = WarehouseGrid(3, 3)
        grid.set_start(0, 0)
        grid.add_pickup("A", 2, 2)
        app.session_state["grid"] = grid
        app.session_state["controller"] = SimulationController(grid)
        app.session_state["last_plan_result"] = None
        app.run()

        app.button(key="plan_route").click().run()
        self.assertEqual(
            app.session_state["controller"].route_status,
            "planned",
        )

        app.button(key="run_simulation").click().run()

        status = app.session_state["controller"].get_status()
        self.assertEqual(status["route_status"], "completed")
        self.assertEqual(status["robot_position"], (0, 0))
        self.assertEqual(status["collected_item_ids"], ["A"])
        self.assertEqual(status["remaining_item_ids"], [])


if __name__ == "__main__":
    unittest.main()
