# Live Demo Script (6–7 minutes)

**Before the talk:** run `run.bat` (Windows) or `./run.sh` once at home so `.venv` exists — after that the app needs no
internet. Open the app at 1366×768 (or full-screen the browser). Have this file and a terminal open as a fallback.

| Time | What to do | What to say |
|---|---|---|
| 0:00–1:30 | **Preset 1 · Normal Pick Run** (loaded by default). Point at the right panel: *Tour cost* Fixed 124 vs NN+2-opt 68. Press **Space** (play), speed ≈ 10. | "The robot first plans *which order* to visit the 6 products: fixed listed order costs 124, nearest-neighbour + 2-opt costs 68 — 45% shorter. Blue = planned path, cyan = trail, the numbers on products are the visiting order. The log at the bottom says which rule fired every tick." |
| 1:30–2:45 | **Compare tab** → preset **4 · Weighted Zones** (select it, then click Compare). Query *start → product A*. Click **Animate searches**. | "Same query, three algorithms. BFS floods by steps and walks straight through the cost-9 congestion — its path costs more (red '+… vs optimal'). Dijkstra and A* both find the cheapest path, but A* expands far fewer cells because its Manhattan heuristic points it toward the goal." Point at the bar chart. |
| 2:45–4:15 | **Simulate tab** → preset **2 · Blocked Aisle**. Press **⏩ (step to next decision)** until the log shows **R3**. Pause there. | "At t=10 the world blocks cell (2,12). The robot doesn't know yet — it only sees cells within its sensor radius (the blue diamond). At t=13 it senses it: OBSERVE line, then R3 *Obstacle on planned path → replanning with A\* from (2,11)*. The orange dashed path is the new route; the orange heat shows the replan search." Then press Space. |
| | Still preset 2: press **R** (reset), play, then select the **Obstacle** tool (**O**) and click a floor cell a few cells ahead of the robot on its blue path. | "This click changes only the *world*. Watch — the robot finds out only when it gets close, then replans." |
| 4:15–5:15 | Preset **3 · Unreachable Product (EDGE CASE)**. Point at product **C** (red ✕) and the Validation panel *before* pressing play. Play. | "Product C is fully enclosed by shelves. Validation flags it before the run, the planner marks it UNREACHABLE and excludes it from the tour, the robot picks the other three and returns home. Yellow banner, no crash." |
| | (optional, if time) Preset **5 · Trapped Mid-Route**, play. | "Events seal the corridor around the robot: R4 → product unreachable, then R5 → no path home → FAILED with a red banner, graceful stop." |
| 5:15–6:30 | **Benchmarks tab.** Show `time_vs_size.png` (log-log) and `tour_quality.png`. | "Empirical check of the Big-O: on the log-log plot the fitted slope of BFS is ≈ 1 (linear) and Dijkstra/A\* are slightly above 1 — the log V factor. On the right, 2-opt is within a few percent of the Held-Karp optimum, while Held-Karp's runtime explodes exponentially — that's why we use the heuristic." |
| 6:30–7:00 | (optional) Compare tab → **Show 2-opt improvements** on preset 6 (Big Warehouse). | "Each orange segment is one accepted 2-opt reversal; the cost counter drops." |

## If something breaks (fallback)

1. Reload the page (F5) — the server keeps nothing important; pick the preset again.
2. If the browser/server fails, use the CLI (prints the ASCII grid with arrows, the pick order, every decision and the
   final metrics):
   ```
   .venv\Scripts\python -m routewise.cli --layout layouts/blocked_aisle.txt --algo astar --strategy 2opt --sensor 1
   .venv\Scripts\python -m routewise.cli --preset unreachable_product
   .venv\Scripts\python -m routewise.cli --preset weighted_zones --algo bfs
   ```
3. Last resort: show the committed plots in `bench/results/` and `bench/results/SUMMARY.md`.
   (Record a short screen capture of steps 1–4 before the presentation and keep it in `docs/` as an extra fallback.)

## Q&A cheat sheet

**Why is A\* optimal here?** h = Manhattan × (smallest cell cost). Every move changes Manhattan distance by exactly 1 and
costs at least that minimum, so h never overestimates (admissible) and h(u) ≤ c(u,v) + h(v) (consistent). With a
consistent heuristic, the first time the goal is popped its cost is optimal. Our tests check A\* cost == Dijkstra cost on
200 random weighted grids.

**What if the heuristic is not admissible?** E.g. Manhattan × 5 on a grid with cost-1 edges overestimates; A\* may pop
the goal via a worse path first and return a suboptimal route. Our "Weighted A\* (w=1.5)" Extension shows exactly this
trade-off: fewer expansions, labelled "suboptimal-allowed".

**Why does BFS fail on weighted grids?** BFS minimises the number of edges, not their total cost. It will walk through a
cost-9 aisle if that is fewer steps. On unit grids BFS == Dijkstra (tested on 200 grids).

**Why 2-opt and not brute force?** k products have k! orders — 12! ≈ 479 M. Held-Karp DP is exact in O(2^k k²) but still
exponential (we cap it at k ≤ 12). NN is O(k²) and 2-opt is O(k²) per sweep; our benchmark shows 2-opt within a few
percent of optimal.

**How big is the optimality gap?** See `bench/results/SUMMARY.md` §3: mean gap of NN and NN+2-opt to Held-Karp for
k = 4…12 on 30 random 40×40 warehouses each.

**How is a blocked cell detected?** Each tick the robot copies the true state of cells within Manhattan radius r into its
known map (OBSERVE). Any cell that became non-walkable is a "new obstacle"; if it lies on the remaining planned path,
rule R3 fires.

**Why replan from the current position?** The robot is already partway along; the cells behind it are irrelevant.
Planning from the start would ignore progress and could send it back. The proposal promised current-position replanning.

**Complexity of the distance matrix?** m = k + 2 POIs, one full Dijkstra each: O(m · V log V). It also gives every leg's
path via the stored parent arrays.

**How do you guarantee no built-ins?** `tools/check_core_purity.py` parses every file in `routewise/core/` with `ast`
and fails on dict/set literals, `dict()/set()/sorted()`, `.sort()`, single-argument `min/max`, and imports of
`heapq/collections/bisect/queue/itertools/functools/numpy/...`. It runs inside the test suite — the build fails
automatically if anyone uses a shortcut.

**Why is the edge cost (cost[u]+cost[v])/2?** It keeps the graph symmetric (d(a,b) = d(b,a)); 2-opt's segment reversal
assumes that. An enter-cost model would be asymmetric.

**Lazy deletion?** Instead of decrease-key we push a new heap entry and skip stale ones on pop; same O((V+E) log V),
heap ≤ O(E) entries. We also implemented an indexed heap with true decrease-key and benchmarked both.

**What next?** Multi-robot coordination (conflict-based search), D\* Lite for incremental replanning, time windows /
capacity constraints, Or-opt / 3-opt moves.
