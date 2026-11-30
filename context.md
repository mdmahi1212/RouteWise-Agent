# Context

- Goal: runnable single-user RouteWise warehouse robot simulator; supplied full spec is in `RouteWise-Agent-Implementation-Task.md`.
- Repository was empty at start. Use Python + Flask + stdlib, vanilla JS/CSS.
- Expected entry point: `python app.py`; tests: `python -m unittest discover -s tests`.
- Keep API state isolated per app and implement dynamic replan from robot's current cell.
- Current UI is a responsive mission-control dashboard with grid resizing, product removal, speed control, mission progress, terrain editing, live obstacle styling, and benchmark table.
