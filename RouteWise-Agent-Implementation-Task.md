# RouteWise-Agent — Implementation Task

Act as a senior full-stack engineer. Build a complete, runnable RouteWise-Agent warehouse robot simulator in the current repository. Do not just describe a solution: inspect the repository, implement the application, run the tests, fix problems, and document how to use it.

Do not ask questions unless a genuine blocker prevents implementation. Use the decisions below for unspecified details. Prefer a working, well-tested end-to-end application over elaborate architecture. Keep your implementation and final explanation concise.

## 1. Project goal

Build a local web application that simulates one autonomous robot in a 2D warehouse. The robot must collect multiple products, return to its home/loading station, avoid shelves, and automatically replan if an obstacle appears during execution.

The application must demonstrate and compare:

- BFS, Dijkstra, and A* pathfinding.
- Fixed-order pickup as a baseline.
- Greedy Nearest Neighbor pickup ordering, improved with 2-opt.
- A rule-based Observe–Decide–Act robot controller.
- Dynamic obstacle insertion and replanning from the robot’s current position.
- Useful statistics and a decision log.

This is a 2D simulator—not a 3D application or a physical-robot integration.

## 2. Work style and scope

- Inspect existing files before modifying them. Preserve useful work and existing conventions.
- If the repository is empty, create a simple, well-organized project structure.
- Implement the application, not a plan or mockup.
- Keep dependencies minimal: Python, Flask, and the standard library. Use vanilla HTML/CSS/JavaScript; do not add React, a database, authentication, WebSockets, or external APIs.
- Use in-memory state for this single-user local demo.
- Include a demo warehouse that can be loaded with one click.
- Do not leave critical TODOs, placeholder algorithms, or buttons that do nothing.

A sensible structure is:

    app.py
    routewise/
      structures.py
      algorithms.py
      warehouse.py
      simulator.py
    templates/index.html
    static/style.css
    static/app.js
    tests/
    requirements.txt
    README.md

Adapt this to the existing repository rather than reorganizing it unnecessarily.

## 3. Defaults and behavior

Use these rules consistently:

- The warehouse is a rectangular grid.
- Movement is four-directional only; no diagonal moves.
- Use a deterministic neighbor order, such as up, right, down, left.
- A cell is either walkable or blocked. Products and Home are overlays on walkable terrain, not terrain types.
- Support normal floor with traversal cost 1 and optional slow floor with integer cost >= 1 (for example, 3).
- A move’s weighted cost is the cost of entering the destination cell. The starting cell incurs no entry cost.
- BFS minimizes number of moves and ignores slow-floor costs. Label this clearly in the UI.
- Dijkstra and A* minimize weighted traversal cost.
- A* uses Manhattan distance multiplied by the minimum possible step cost. Keep this heuristic admissible.
- Home is both the robot’s initial position and its return destination.
- Fixed-order mode visits products in their configured/creation order.
- Optimized mode uses Nearest Neighbor followed by 2-opt.
- The product count and demo grid should be small enough for interactive use; avoid exact TSP search.
- Products unreachable at the time of planning must be reported clearly. Do not loop forever or silently claim success. Safest behavior: stop or pause the run and list the unreachable products.
- Prevent invalid configurations: out-of-bounds positions, duplicate Home/products, products on walls, and obstacles on Home, products, or the robot.

## 4. Algorithm and data-structure requirements

Implement all main algorithms and data structures from scratch.

### Important course constraint

In the algorithmic core:

- Do not use `heapq`, `queue.PriorityQueue`, NetworkX, or another library implementation of these algorithms/data structures.
- Do not use Python `set` or `dict` as the core search/visited/priority-queue representation.
- Do not use `sorted()` or `.sort()` to perform core algorithm work.
- Use indexed lists/arrays, such as 2D matrices for visited, distance, and parent state.
- API request/response JSON may naturally use dictionaries; keep the restriction focused on the algorithmic core.

### Required data structures

- Implement a custom FIFO queue for BFS. It must not use repeated `list.pop(0)`; use a circular buffer or a list with a moving head index.
- Implement a custom binary min-heap for Dijkstra and A*. Write its own push, pop, sift-up, sift-down, and comparison logic. Handle equal priorities deterministically.

### Required pathfinding behavior

Provide a pathfinding interface that returns, at minimum:

- The path as ordered grid coordinates, including start and goal.
- Whether a path exists.
- Path step count.
- Path cost.
- Nodes explored.
- Elapsed search time in milliseconds.

Handle start equals goal, invalid coordinates, blocked endpoints, and unreachable destinations safely.

- BFS: shortest path in number of steps on an unweighted grid.
- Dijkstra: lowest-cost path on weighted terrain.
- A*: lowest-cost path using the admissible Manhattan heuristic.
- Use parent arrays and reconstruct paths without recursive search.
- Handle stale priority-queue entries correctly.
- Complexity may be documented as BFS `O(V+E)` and Dijkstra/A* typically `O((V+E) log V)` with the custom binary heap.

### Pickup-order optimization

- Build pairwise route costs between the current position, products, and Home using the selected pathfinding algorithm.
- Nearest Neighbor must select the nearest remaining product using a manual scan and deterministic tie-breaking; do not sort products.
- Apply 2-opt to improve the route while keeping the starting and return positions fixed.
- Accept a reversal only if its full tour cost strictly decreases.
- Since entering-cell costs can make pairwise costs directional, calculate the full candidate tour cost when evaluating a reversal rather than relying on a symmetric-only shortcut.
- Stop when a full pass finds no improvement. Report the resulting order and cost.
- Never claim the heuristic route is globally optimal.

## 5. Autonomous agent and dynamic replanning

Implement a clear rule-based Observe–Decide–Act controller.

The controller should observe the robot’s position, remaining products, map, active target, route, and run status. It should decide the next target/action, execute one cell of movement at a time, collect products on arrival, and return Home after the final pickup.

Suggested states: `idle`, `running`, `paused`, `completed`, and `error`/`unreachable`.

Required behavior:

1. Start at Home.
2. Calculate a pickup order and a path to the next target.
3. Move one cell at a time; never enter a wall or blocked cell.
4. Mark a product collected when the robot reaches it.
5. Continue to the next uncollected product.
6. Return Home and mark the simulation completed after all products are collected.
7. Log important decisions and events.

When a new obstacle is added during a run:

- Reject it if it covers Home, a product, or the robot’s current cell.
- Update the warehouse map.
- Replan from the robot’s CURRENT position—not from Home.
- Keep already collected products collected.
- In fixed-order mode, keep the remaining product order.
- In optimized mode, optimize the remaining products from the current position.
- Invalidate any cached routes/costs affected by the map change.
- If the remaining task becomes impossible, pause safely and report which target(s) are unreachable.
- Allow the user to remove an obstacle and request replanning again.

A simple discrete controller is sufficient; do not introduce unnecessary robotics abstractions.

## 6. Backend and API

Use Flask and provide a testable app factory if practical. Keep the simulator state isolated per created app so tests do not share state.

A simple JSON API may use these endpoints:

- `GET /api/state`
- `POST /api/configure`
- `POST /api/start`
- `POST /api/tick` — advance one cell while running
- `POST /api/step` — manually advance one cell while paused
- `POST /api/pause`
- `POST /api/resume`
- `POST /api/obstacle` — add or remove an obstacle
- `POST /api/replan`
- `POST /api/reset`
- `POST /api/benchmark`

Use a consistent response shape, for example:

    {"ok": true, "state": {...}, "error": null}

Return useful HTTP errors for invalid input; never expose a traceback to the UI. Validate dimensions, coordinates, terrain costs, algorithms, strategies, and product positions on the server as well as the client.

The frontend may animate by polling `/api/tick` on a JavaScript timer. Do not use WebSockets.

## 7. User interface

Create a polished, responsive, single-page interface using HTML, CSS, and vanilla JavaScript.

Include:

- An editable grid with clear visual styles for floor, walls/shelves, slow terrain, Home, products, robot, collected products, and the current route.
- A tool selector for editing floor/walls/slow terrain, placing Home, placing products, and adding/removing dynamic obstacles.
- Controls for grid size or a clear reset/default-grid option.
- A “Load Demo” action.
- Selectors for BFS / Dijkstra / A* and fixed-order / Nearest Neighbor + 2-opt.
- Start, pause, resume, single-step, reset, and replan controls.
- Visible current target, pickup order, robot position, and run status.
- A decision log with readable messages such as planning, pickup, obstacle detection, and replanning.
- Metrics for total robot steps, actual travel cost, search nodes explored, elapsed/planning time, and number of replans.
- Clear warnings when BFS is minimizing steps rather than weighted cost, or a target is unreachable.
- Useful loading/error feedback for failed API calls.

Use text-based DOM updates safely (for example, `textContent`) and do not insert untrusted strings as raw HTML. Keep the design understandable and demonstrative rather than spending time on decorative complexity.

## 8. Benchmarks and evaluation

Provide a simple benchmark action that runs repeatable comparisons on the same map:

- BFS versus A* on an unweighted scenario.
- Dijkstra versus A* on a weighted scenario.
- Fixed order versus Nearest Neighbor + 2-opt.
- Nearest Neighbor versus Nearest Neighbor + 2-opt.

Report relevant values such as elapsed time, nodes explored, path steps/cost, and total tour cost. Do not assert that a faster runtime is guaranteed on small maps. Include a small table and, if practical, a simple chart drawn with CSS or canvas—no chart dependency is required.

Clearly distinguish:

- `travel_steps`: physical moves made.
- `travel_cost`: sum of actual entered-cell costs.
- Search nodes and timing: algorithm work, not robot animation duration.

## 9. Tests and documentation

Use Python’s standard `unittest` unless the repository already has a test framework.

At minimum, test:

- Custom queue FIFO behavior.
- Custom min-heap ordering and equal-priority handling.
- BFS returns a shortest-step route.
- Dijkstra finds a cheaper weighted route even when it has more steps.
- A* returns the same optimal cost as Dijkstra on weighted test maps.
- Start equals goal, blocked endpoints, and unreachable goals.
- Nearest Neighbor returns each required product exactly once.
- 2-opt preserves fixed endpoints and never increases the route cost.
- A full simulation collects products and returns Home.
- Dynamic obstacle insertion replans from the robot’s current position, avoids the blocked cell, and allows the run to continue when a detour exists.
- Unreachable targets fail safely without hanging.
- API validation rejects malformed/out-of-bounds configurations.

Never assert exact elapsed timings in tests.

Write a concise README with:

- What the application does.
- Setup and run instructions.
- Test command.
- UI controls.
- Algorithm explanations and limitations.
- Data-structure constraints and complexity.
- Note that the application is a single-user, in-memory simulator.

Provide `requirements.txt`. The app should run with:

    pip install -r requirements.txt
    python app.py

and tests should run with:

    python -m unittest discover -s tests

## 10. Completion checklist

Before finishing, verify all of the following:

- The application launches and the demo can be run to completion.
- The robot visibly moves cell by cell, collects every reachable product, and returns Home.
- Adding an obstacle mid-route causes safe replanning from the current robot location.
- An unreachable task produces a clear error/status instead of hanging.
- BFS, Dijkstra, A*, fixed-order, and Nearest Neighbor + 2-opt are selectable and functional.
- Statistics and the decision log update during execution.
- Tests pass and README instructions are accurate.
- The core algorithm modules do not use `heapq`, `sorted()`, `.sort()`, or `dict`/`set` for search/visited/priority-queue logic.

Work through any existing failures, run the tests, and then provide a brief final response listing what you implemented, how to run it, and the test result. Do not return only a plan.