# RouteWise-Agent

**Autonomous warehouse robot simulator — adaptive pathfinding + multi-item route optimisation.**

One robot in a 2D warehouse plans a multi-item pickup tour (which products, in what order), computes shortest routes
on a grid graph with BFS / Dijkstra / A\*, executes them with an **Observe → Decide → Act** agent loop, senses newly
blocked aisles within its sensor radius and **replans from its current position**, skips unreachable products cleanly,
and reports benchmarks comparing algorithms, layouts and tour strategies. Every core algorithm and data structure is
implemented **from scratch** — and a checker enforces it.

**▶ Live demo: https://mdmahi1212.github.io/RouteWise-Agent/** — runs the same Python code in your browser via Pyodide (first load ≈ 10 s, needs internet; the local app below works fully offline).

*Algorithms and Lab (알고리즘및실습) · Sejong University · Dept. of AI & Data Science · Fall 2026 · Free-topic project.*

![Blocked-aisle replan: orange dashed reroute after the sensor detects the striped blocked cell](docs/screenshot_replan.jpg)

## Features

- Grid editor (floor / shelf / wall / cost 1–9 / products / start & station / obstacles), seeded aisle-style
  warehouse generator, resize, import/export (JSON + text grid, drag-and-drop), live validation (unreachable products
  flagged *before* the run).
- BFS, Dijkstra, A\* (Manhattan × min cost, admissible + consistent), Weighted A\* *(Extension)*, plus
  Bellman-Ford and DFS from the lectures (DFS shown as the non-shortest contrast).
- Pickup order: fixed order (baseline), nearest neighbour, NN + 2-opt (main), Held-Karp exact DP for k ≤ 12 *(Extension)*.
- Agent with a **known map vs true world**, sensor radius 1–3, rules R1–R7 (+ R8 *Extension*), plain-English decision
  log with rule badges, scheduled events, live obstacle clicks, Chaos button *(Extension)*.
- **2D / 3D view toggle:** our own 3D renderer (perspective projection, shading, depth sort on a plain canvas — no WebGL/library): racks with boxes, walls, hazard barriers, robot model; orbit / pan / zoom / follow robot.
- Visual explanation: explored-cell heat map in real expansion order, planned path (blue), reroute (orange dashed),
  trail, sensor diamond, tour-order badges, state banners (success / warning / error).
- Compare tab: BFS | Dijkstra | A\* side by side + tour strategies with an animated 2-opt replay.
- Benchmarks tab: precomputed plots + a 3-second in-browser benchmark. About tab with Big-O cards and the team table.
- Runs **fully offline** (no CDN; charts are drawn by our own small canvas module).

## Quick start (3 commands)

```bash
cd routewise-agent
run.bat            # Windows   (or:  ./run.sh   on macOS/Linux)
# → creates .venv on first run, installs requirements, starts http://127.0.0.1:5000 and opens the browser
```

First run needs internet once for `pip install` (Flask, matplotlib, pytest). After that the app works offline.
For a machine that will never be online: on a connected machine run `pip download -r requirements.txt -d wheels`
and copy the `wheels/` folder next to `run.bat` — the scripts install from it automatically.

Manual alternative: `python -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`,
`.venv\Scripts\python run_server.py --port 5000`.

## Using the UI

| Area | What it does |
|---|---|
| **Preset ▾** | load one of the 8 built-in scenarios |
| **Tools** (keys 1–8, O) | paint floor/shelf/wall/cost, add/remove products, set start (Shift+click = station), obstacle, erase |
| **Run settings** | algorithm, strategy, sensor radius, seed |
| **▶ ⏭ ⏩ ⟲ ⚡** | play/pause (Space), step one tick (→), step to the next decision, reset (R), Chaos |
| **Overlays** | explored cells, planned path, trail, sensor radius, cost numbers, tour order, robot's known map |
| **Obstacle during a run** | changes the *world* only; the robot discovers it when it comes within sensor range |
| **Zoom / pan** | mouse wheel / right-drag; double-click resets |
| **?** | keyboard-shortcut help |

## Presets (also in `layouts/` as `.json` and `.txt`)

| # | Preset | Shows | Result |
|---|---|---|---|
| 1 | Normal Pick Run | 15×20, 6 products | fixed order 124 → NN+2-opt 68; all picked; returns home |
| 2 | Blocked Aisle | block event at t=10 on the planned aisle | sensed at t=13 → R3 replan (orange) → DONE |
| 3 | Unreachable Product *(edge)* | C enclosed by shelves | flagged before the run, skipped, others picked |
| 4 | Weighted Zones | aisles cost 5–9 | BFS run costs more; A\* == Dijkstra cost with fewer expansions |
| 5 | Trapped Mid-Route *(edge)* | events seal the corridor | R4 → R5 → FAILED, red banner, no crash |
| 6 | Big Warehouse | 60×60, 12 products | scale; 2-opt 232 vs NN 284 vs fixed 464 |
| 7 | Empty Order *(edge)* | 0 products | DONE at tick 1, "Nothing to pick" |
| 8 | Product at Station *(edge)* | product on the start cell | picked at tick 1 with distance 0 |

## Project structure

```
routewise-agent/
├── routewise/core/        ★ FROM-SCRATCH ZONE (purity-checked)
│   grid.py fifo_queue.py min_heap.py merge_sort.py search_result.py
│   stack.py relax.py bfs.py dfs.py dijkstra.py bellman_ford.py astar.py search.py path_utils.py
│   distance_matrix.py tour.py agent.py simulation.py
├── routewise/io/          layout_io.py (text/JSON/generator), presets.py
├── routewise/api/         server.py (Flask REST), serialize.py
├── routewise/cli.py       terminal fallback
├── web/                   templates/index.html, static/css, static/js (canvas UI, own charts)
├── layouts/               8 preset layouts (.json + .txt)
├── bench/                 run_benchmarks.py, plots.py, results/ (CSV + PNG + SUMMARY.md)
├── tests/                 pytest suite (76 tests)
├── tools/check_core_purity.py
└── docs/                  COURSE_MAPPING.md, COMPLEXITY.md, ARCHITECTURE.md, DEMO_SCRIPT.md, SLIDES_OUTLINE.md
```

## Algorithms

| Algorithm / structure | File | Time | Space | From scratch |
|---|---|---|---|---|
| Circular FIFO queue (head/tail, n−1 items) | `core/fifo_queue.py` | enqueue amortized O(1), dequeue O(1) | O(n) | ✔ |
| Binary min-heap (+ indexed heap, Ext.) | `core/min_heap.py` | push/pop O(log n), heapify O(n) | O(n) | ✔ |
| Merge sort (top-down, Lecture 04) | `core/merge_sort.py` | Θ(n log n) | O(n) | ✔ |
| BFS | `core/bfs.py` | O(V + E) = O(V) | O(V) | ✔ |
| Dijkstra (lazy deletion) | `core/dijkstra.py` | O((V + E) log V) | O(V) | ✔ |
| A\* (Manhattan × min cost) | `core/astar.py` | O((V + E) log V) worst | O(V) | ✔ |
| Distance matrix (m Dijkstra runs) | `core/distance_matrix.py` | O(m · V log V) | O(m · V) | ✔ |
| Nearest neighbour | `core/tour.py` | O(k²) | O(k) | ✔ |
| 2-opt (first improvement) | `core/tour.py` | O(k²) per sweep | O(k) | ✔ |
| Held-Karp DP (Ext., k ≤ 12) | `core/tour.py` | O(2^k · k²) | O(2^k · k) | ✔ |
| Agent tick (Observe–Decide–Act) | `core/agent.py` | O(r²) + replan cost | O(V) | ✔ |

| Stack (Lab 05) | `core/stack.py` | push/pop O(1) | O(n) | ✔ |
| DFS (Lecture 11, for contrast) | `core/dfs.py` | O(V + E) | O(V) | ✔ |
| Bellman-Ford (Lecture 12) | `core/bellman_ford.py` | O(V · E) | O(V) | ✔ |

**Course mapping:** every structure follows the course's CLRS pseudocode (BFS colours / d / π,
INITIALIZE-SINGLE-SOURCE + RELAX, MIN-HEAPIFY, head/tail circular queue, MERGE-SORT(A,p,r)) — see
[`docs/COURSE_MAPPING.md`](docs/COURSE_MAPPING.md) for lecture-by-lecture references.

Details, proofs and the symmetric edge-cost argument: [`docs/COMPLEXITY.md`](docs/COMPLEXITY.md).
Architecture and the rule table: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## "From scratch" policy + purity checker

`routewise/core/` uses only plain Python (`list`, `tuple`, ints, floats, loops, our own classes). Forbidden there:
`dict`/`set`/`frozenset`, `{}` literals and comprehensions, `sorted`, `.sort()`, `heapq`, `collections`, `bisect`,
`queue`, `itertools`, `functools`, single-argument `min`/`max`, numpy/scipy/networkx. Visited/dist/parent/closed
structures are flat lists indexed by `cell_id = r * cols + c`. JSON dicts are converted at the API boundary.

```bash
.venv\Scripts\python tools\check_core_purity.py     # → "Purity check passed: 0 violations"
```

It walks the AST of every core file and exits with code 1 (printing `file:line`) on any violation. It also runs inside
the test suite (`tests/test_purity.py`): **the build fails automatically if anyone uses a built-in shortcut.**

## Tests

```bash
.venv\Scripts\python -m pytest          # 76 tests, ~6 s
```

Covers: data structures (FIFO wrap-around/growth/underflow, heap order without `sorted`, heapify, ties, merge sort),
handcrafted 5×5 grids, BFS == Dijkstra on 200 unit grids, **A\* == Dijkstra on 200 weighted grids** (+ path validity,
A\* expands ≤ Dijkstra), edge cases (src == dst, blocked endpoints, enclosed goal, 1×1, 1×N, open, fully walled),
distance-matrix symmetry, tour inequalities (Held-Karp == brute force ≤ 2-opt ≤ NN), all 8 presets with every
algorithm × strategy, per-tick invariants (≤ 1 cell per tick, never on a blocked cell), determinism, R8, layout
round-trips, every API endpoint (200 and 400 cases), and purity.

## Benchmarks

```bash
.venv\Scripts\python bench\run_benchmarks.py --quick    # ~20 s
.venv\Scripts\python bench\run_benchmarks.py --full     # ~90 s, used for the committed results
```

Key results (full run, see [`bench/results/SUMMARY.md`](bench/results/SUMMARY.md)):

- **Empirical complexity:** log-log slope of time vs V at 25% obstacles — BFS **1.07**, Dijkstra **1.15**
  (linear + log factor), A\* 0.98. At 200×200, A\* expands ~2.7 k cells vs ~29.8 k for Dijkstra.
- **BFS on weighted grids** costs on average **36.9%** more than optimal (0% on unit grids).
- **Tours:** NN + 2-opt saves **18–69%** vs fixed order and is within **0–1.9%** of Held-Karp optimal (k ≤ 12);
  Held-Karp takes 43 ms at k = 12 vs 0.05 ms for 2-opt — exponential growth.

| | |
|---|---|
| ![time vs size](bench/results/time_vs_size.png) | ![tour quality](bench/results/tour_quality.png) |
| ![nodes expanded](bench/results/nodes_expanded.png) | ![tour runtime](bench/results/tour_runtime.png) |

## CLI fallback

```bash
.venv\Scripts\python -m routewise.cli --layout layouts/blocked_aisle.txt --algo astar --strategy 2opt --sensor 1
```

Prints the ASCII grid with the path as arrows, the tour comparison, the condensed decision log and final metrics.

## Team

| Member | Student ID | Contribution |
|---|---|---|
| Joy Nahid Hasan | 23013102 | TODO |
| Mazumder Md Tahmid | 23013081 | TODO |
| Samiul Islam | 24013643 | TODO |
| Tushar Mohammah Mahi Imran | 24013610 | TODO |
| Mohammed Arafat | 24012958 | TODO |

## Extensions (beyond the approved scope)

Held-Karp optimal tours (k ≤ 12) · Weighted A\* (w = 1.5) · R8 restore-when-cleared · Chaos button ·
indexed decrease-key heap + benchmark · robot's-known-map overlay.

## Known limitations

- One robot only; 4-connected movement; picking takes one tick.
- Traversal costs are static (only blocking/unblocking is dynamic).
- The server keeps simulations in memory (single process, up to 50 sessions) — fine for a demo, not multi-user.
- Charts use our own lightweight canvas module instead of Chart.js (keeps the app dependency-free and offline);
  fonts fall back to the system UI/mono fonts.
- First-time setup needs internet for `pip install` unless a `wheels/` folder is provided.
