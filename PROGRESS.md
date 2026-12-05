# RouteWise-Agent — build progress (agent working notes)

Spec: `../RouteWise-Agent_MASTER_PROMPT.md`. Python venv: `.venv` (py 3.15, Flask 3.1.3, matplotlib 3.11.2, pytest 9.2.0).
Run python as `.venv/Scripts/python`.

## Status
- [x] Phase 1 skeleton + `tools/check_core_purity.py`
- [x] Phase 2 core DS: grid.py (Grid/Product/Event/Warehouse), fifo_queue, min_heap (+IndexedMinHeap), merge_sort
- [x] Phase 3 bfs/dijkstra(+dijkstra_all, dijkstra_indexed)/astar(weight)/path_utils/search.py dispatcher
- [x] Phase 4 distance_matrix, tour.py (fixed/nn/2opt/held_karp/brute_force/permutations)
- [x] Phase 5 agent.py (rules R1-R8, LogEntry, SearchRecord), simulation.py (Lcg, validate_layout, events, chaos)
- [x] io: layout_io.py (text/json/generator), presets.py (8 presets, all behave per §9 — smoke-tested)
- [x] tests/ (71 pass)  - [x] api/server.py + serialize.py  - [x] cli.py  - [x] layouts/ exported
- [x] web/ (verified in browser at 1366x768: simulate/compare/2-opt replay/bench/about)  - [x] bench (full run 90 s, results committed)
- [x] docs/ + README  - [x] run.bat/run.sh/run_server.py + requirements.txt
- ALL PHASES DONE. Course-aligned (docs/COURSE_MAPPING.md): CLRS queue/stack/heap/merge-sort names, BFS colours, RELAX, + DFS & Bellman-Ford (76 tests). Remaining for team: fill TODO contribution cells (README, index.html About tab, SLIDES_OUTLINE), make PPT, record fallback GIF.
- Charts: own `web/static/js/charts.js` (no Chart.js download → offline, no 3rd-party fetch). Fonts: system stack.
- UI theme: light (2026-12-06), robot sprite `drawRobot` in renderer.js; presets moved products onto pick faces (shelf or wall adjacency).

## Key decisions
- Agent replans in the tick it detects (no move that tick); R6 plans next leg AND moves same tick.
- LogEntry has `cells: list[int]` (no dict in core). Phases: OBSERVE/DECIDE/ACT/WORLD.
- Text format: `%` = blocked, `@start r c`, `@station r c`, `@block t r c`, `@unblock t r c`.
- GitHub: mdmahi1212/RouteWise-Agent (main = default; old `master` kept). Pages live at https://mdmahi1212.github.io/RouteWise-Agent/ via .github/workflows/pages.yml + tools/build_pages.py (static mode: api.js runs routewise/ in Pyodide v0.27.2 through Flask test client).
- 3D view: web/static/js/view3d.js (own canvas renderer), 2D/3D toggle top-left of the grid.
