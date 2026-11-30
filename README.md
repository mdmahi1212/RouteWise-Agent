# RouteWise Agent

A local, single-user Flask simulator for one warehouse robot. It plans product pickups, moves cell by cell, avoids shelves, and replans when a dynamic obstacle changes the map. State lives in memory and resets when the process restarts.

## Run

```powershell
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. Run tests with `python -m unittest discover -s tests`.

## Use

Load Demo creates a sample warehouse. Create a new grid (2–40 columns by 2–30 rows), select BFS, Dijkstra, or A*, choose fixed order or Nearest Neighbor + 2-opt, then dispatch. Pause, Resume, one-cell Step, Reset, and Replan control execution. Adjust animation speed from 100–1000 ms per cell. The map editor can place Home and products, change permanent shelves or slow terrain, and add/remove temporary obstacles. The product panel removes configured pickups. Mission progress, active destination, decision log, travel distance, weighted travel, search effort, planning time, and replan count update during execution. Benchmark compares search work and pickup-order costs.

BFS minimizes movement count and ignores slow-floor costs. Dijkstra and A* minimize entered-cell terrain cost; A* uses Manhattan distance times minimum terrain cost. Fixed order follows creation order. The heuristic optimizer uses nearest neighbor and a strict-improvement 2-opt pass; it is not globally optimal. Four-way movement uses up, right, down, left tie order.

The search core uses a moving-head FIFO queue for BFS, a custom stable binary min-heap for weighted search, and indexed matrices for distances, visited flags, and parents. BFS is `O(V+E)`; Dijkstra and A* are typically `O((V+E) log V)`. Search timings and nodes measure planning work, not animation time. `travel_steps` are physical moves; `travel_cost` sums entered-cell weights.

The API is exposed under `/api`; `create_app()` creates an isolated simulator for tests. No database, external services, or physical robot integration is used.
