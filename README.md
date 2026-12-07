# RouteWise Agent

RouteWise is a warehouse routing simulator for the Algorithms and Lab term
project. Up to three robots collect pickup items in a grid warehouse and
return home without colliding. A 3D web UI shows each algorithm step: the
search frontier, the planned routes and the robots driving them.

## What it does

- **Shortest paths** between two cells with BFS, Dijkstra or A* (Manhattan heuristic)
- **Pickup tour** for one robot: Nearest Neighbor, optionally improved by 2-opt
- **Fleet planning** for two or three robots: greedy insertion assigns pickups,
  and space-time A* schedules collision-free, tick-by-tick paths
- **Dynamic replanning**: place an obstacle or shelf during playback and the
  robots replan from where they stand
- **Search visualizer**: animates the cells each algorithm explores, colored by visit order
- **Side-by-side comparison**: 2 or 3 panels animate on one clock, so the option
  that does less work finishes first: BFS vs Dijkstra vs A*, Nearest Neighbor vs
  2-opt, or the same job done by 1, 2 and 3 robots
- **3D view and 2D map**, plus a live minimap in 3D. The 2D map is drawn as a dotted
  sheet with raised shelves, obstacles, boxes and robots that cast shadows
- **Follow camera**: pick R1, R2 or R3 and the camera tracks that robot from above,
  in 3D or in the 2D map (scroll to zoom)
- **Benchmark tab**: time and explored cells vs. grid size from 10 × 10 to 80 × 80
- **AI assistant tab**: ask questions or give instructions with a local model, an
  OpenCode model or a hosted API. It can operate the app (build layouts, place items,
  plan, play, compare, benchmark) and read attached images and text files

## Run it

Requires Python 3.10 or newer. The 3D engine (Three.js) loads from a CDN, so
the browser needs internet access.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

Open http://127.0.0.1:5000.

Run the unit tests:

```powershell
py -m unittest discover -s tests -v
```

## Using the UI

| Area | What it does |
|---|---|
| Warehouse | Grid size (10–40), ready-made layouts, save and load layouts |
| Build tools | Shelf, obstacle (crates, cones, barrier, pallet), pickup, robot home, erase. Click a tile to place; right-click erases |
| Route planning | Choose BFS, Dijkstra or A*, toggle 2-opt, plan |
| Playback | Play, pause, step one tick, reset, speed, and a timeline you can scrub |
| View | 3D (drag to rotate) or 2D map (editable); Follow Off / R1 / R2 / R3 tracks a robot from above in either view |
| Compare tab | Side-by-side panels: Algorithms (pick 2 or 3), Tour (NN vs 2-opt) or Fleet size (1 vs 2 vs 3 robots) |
| AI tab | Choose a provider and model, attach files or images, ask questions or give instructions; actions run on their own or wait for Apply |
| Other tabs | Run results and printed coordinates, Search on the main map, Benchmark, Big-O |

Shortcuts: `Space` play/pause, `S` step, `R` reset, `P` plan, `1`–`5` tools, `V` 3D / 2D, `F` follow next robot.

## AI assistant

The AI tab is optional; everything else works without it. When the tab opens,
the server looks for models on the computer it runs on:

| Provider | How it is found |
|---|---|
| Ollama | `http://127.0.0.1:11434` (or `OLLAMA_HOST` / `ROUTEWISE_OLLAMA_URL`); installed chat models are listed |
| LM Studio, llama.cpp / LocalAI, Jan | Ports 1234, 8080 and 1337 (override with `ROUTEWISE_LMSTUDIO_URL`, `ROUTEWISE_LLAMACPP_URL`, `ROUTEWISE_JAN_URL`) |
| OpenCode | The `opencode` CLI on `PATH` or in its usual install folders (override with `ROUTEWISE_OPENCODE_BIN`); models come from `opencode models` |
| OpenAI, Anthropic, Gemini, OpenRouter, Groq, OpenCode Zen, Custom URL | Need an API key |

API keys can be typed in the AI tab or set as environment variables before
starting the server: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`
(or `GOOGLE_API_KEY`), `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `OPENCODE_API_KEY`,
`ROUTEWISE_CUSTOM_API_KEY`. A key typed in the tab stays in the browser (in
local storage only if "Remember keys" is ticked) and is sent with each request; the
server never saves it.

The assistant receives a summary of the current layout and plan, plus any
attached files: images (PNG, JPEG, WebP, GIF, up to 6 MB, for models that read
images) and text files such as CSV, JSON or Markdown (up to 200 KB). Use
**Attach**, drag files onto the message box, or paste an image.

It can answer questions and operate the app. A reply may contain up to 25
actions from the fixed list in `src/ai/actions.py`:

| Group | Actions |
|---|---|
| Layout | `new_layout`, `set_grid_size`, `place`, `erase`, `fill_rect`, `erase_rect`, `clear_layout`, `save_layout`, `load_layout` |
| Planning | `set_algorithm`, `set_two_opt`, `plan_route` |
| Playback and view | `playback`, `set_speed`, `set_view`, `follow_robot`, `open_tab` |
| Analysis | `run_search`, `compare`, `close_compare`, `run_benchmark`, `get_status` |

The server checks every action (name, argument types, ranges, cells inside the
grid) and drops invalid ones. The browser runs the rest in order through the
same functions as the buttons and shows a ✓ or ✗ for each. Untick "Let the
assistant act on its own" to approve each set of changes with Apply all. The
assistant cannot run code or reach anything outside this page. OpenCode runs
with its read-only `plan` agent in an empty temporary folder.

## Suggested demo (2–3 test cases plus an edge case)

1. **Normal case:** Demo warehouse, A*, Plan, Play. R1 collects all three items and returns home.
2. **Algorithm comparison:** Compare tab, Algorithms, pick BFS, Dijkstra and A*, goal "Far corner".
   Three panels run together; A* finishes first with far fewer cells for the same distance.
3. **Fleet:** Fleet · 3 robots layout, 2-opt on, Plan, Play. Robots wait or detour to avoid collisions.
4. **Edge case, blocked route:** during playback, place obstacles on a robot's path. It replans.
   Wall in a pickup completely and the app reports it as unreachable (also covered by tests).

## Project structure

```text
app.py                       Starts the Flask server
web/
  server.py                  JSON API; rebuilds the grid and calls the algorithms
  static/index.html          UI layout
  static/css/app.css         Styles
  static/js/main.js          UI controller: editing, planning, playback, views, tabs
  static/js/scene.js         Three.js scene: floor, camera, routes, search overlay
  static/js/map2d.js         2D map renderer (2D view, minimap, comparison panels)
  static/js/compare.js       Side-by-side comparison view
  static/js/palette.js       Shared colors for 2D, 3D and charts
  static/js/models.js        Procedural 3D models: racks, obstacles, packages, robots
  static/js/presets.js       Ready-made layouts
  static/js/charts.js        Canvas bar and line charts
  static/js/assistant.js     AI tab: provider and model picker, chat, attachments, actions
src/
  data_structures/
    queue.py                 Circular FIFO queue
    min_heap.py              Binary min-heap
    hash_map.py              Hash map with separate chaining
  algorithms/
    bfs.py                   Breadth-first search
    dijkstra.py              Dijkstra with the custom min-heap
    astar.py                 A* with Manhattan distance
    nearest_neighbor.py      Greedy pickup tour
    two_opt.py               2-opt tour improvement
    greedy_insertion.py      Assign pickups to robots
    space_time_astar.py      Collision-free scheduling for one robot
  warehouse/                 Grid model and grid-to-graph conversion
  services/                  Controllers that combine the algorithms
  benchmark/                 Seeded benchmark scenarios
  storage/                   SQLite storage for layouts and benchmark results
  ai/                        AI assistant: provider discovery, chat, action checks
tests/                       Unit tests
```

## Implementation notes

The planning code uses the project's own data structures: priority queues use
`MinHeap`, BFS uses `Queue`, and keyed lookups in the fleet planner use
`HashMap`. Flask, SQLite and Three.js are used for the server, storage and UI.

## Complexity

V = cells, E ≤ 4V moves between cells, k = pickups, R = robots (≤ 3),
S = cost of one shortest-path search, T = time horizon in ticks.

| Operation | Time | Space |
|---|---|---|
| Queue enqueue / dequeue | O(1) | O(V) |
| Min-heap insert / extract-min | O(log n) | O(n) |
| Hash map put / get | O(1) average | O(n) |
| BFS | O(V + E) | O(V) |
| Dijkstra (binary heap) | O((V + E) log V) | O(V + E) |
| A* (Manhattan heuristic) | O((V + E) log V) worst case | O(V + E) |
| Nearest Neighbor tour | O(k² · S) | O(V) |
| 2-opt, one full scan | O(k⁴): O(k²) reversals, each scored in O(k²) | O(k²) |
| Greedy insertion | O(k · (R + k) · S), shortest paths cached | O(k²) |
| Space-time A*, one robot | O(VT log(VT)) | O(VT) |

**Empirical check:** the Benchmark tab runs seeded 10 × 10, 20 × 20, 40 × 40 and
80 × 80 warehouses and plots time and explored cells against V. Results are
stored in `data/routewise.db`.

## Team

| Member | Contribution |
|---|---|
| _Name_ | _Contribution_ |
| _Name_ | _Contribution_ |
| _Name_ | _Contribution_ |
| _Name_ | _Contribution_ |
