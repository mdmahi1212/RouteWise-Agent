# Slides Outline (8–10 slides, 5–10 min)

### 1 · Title
- **RouteWise-Agent** — Autonomous Warehouse Robot Simulator
- Adaptive pathfinding + multi-item route optimisation
- Algorithms and Lab (알고리즘및실습), Sejong University, Fall 2026
- **Visual:** screenshot of preset 1 mid-run (blue path, trail, order badges).
- **Notes:** one sentence pitch: "one robot, many products, blocked aisles — it plans, notices, and replans."

### 2 · Team (required by the instructor)
| Member | ID | Contribution |
|---|---|---|
| Joy Nahid Hasan | 23013102 | TODO |
| Mazumder Md Tahmid | 23013081 | TODO |
| Samiul Islam | 24013643 | TODO |
| Tushar Mohammah Mahi Imran | 24013610 | TODO |
| Mohammed Arafat | 24012958 | TODO |
- **Notes:** each member says their part in one line.

### 3 · Problem & motivation
- Pickers waste time walking: order of visits and route choice dominate cost.
- Aisles get blocked (pallets, congestion) — plans must adapt.
- Our scope: 1 robot, 2D warehouse, multiple products, ≥ 2 pickup-order strategies, automatic rerouting.
- **Visual:** warehouse grid with products + one blocked cell.
- **Notes:** emphasise "approved scope fully delivered; extras labelled Extension".

### 4 · System architecture
- Browser (canvas UI) ↔ Flask API ↔ Simulation → Agent → {Pathfinding, Tour} → own data structures.
- Strict "from scratch" core zone; I/O/UI in a separate shell zone.
- Purity checker (`ast`) runs in the test suite.
- **Visual:** mermaid diagram from `docs/ARCHITECTURE.md`.
- **Notes:** "No dict ever enters core; the build fails if someone calls sorted()."

### 5 · Pathfinding: BFS / Dijkstra / A*
- BFS O(V) — optimal only for unit costs (warning badge on weighted grids).
- Dijkstra O(V log V) — own binary heap, lazy deletion.
- A* — h = Manhattan × min cost: admissible + consistent ⇒ same cost as Dijkstra, far fewer expansions.
- **Visual:** Compare-tab screenshot on Weighted Zones + `nodes_expanded.png`.
- **Notes:** quote the numbers from SUMMARY.md (e.g. A* expands X% of Dijkstra's nodes at 200×200).

### 6 · Tour optimisation
- Distance matrix: m Dijkstra runs, O(m V log V).
- Fixed order (baseline) → Nearest neighbour O(k²) → 2-opt O(k²)/sweep.
- Extension: Held-Karp DP O(2^k k²) for k ≤ 12 → measured optimality gap.
- **Visual:** `tour_quality.png` + `tour_runtime.png`.
- **Notes:** "2-opt saves ~Y% vs fixed and is within Z% of optimal; Held-Karp explodes — that's why we use the heuristic."

### 7 · Agent loop & replanning
- Known map vs world; sensor radius r (1–3).
- Observe → Decide (rules R1–R7, R8 Ext.) → Act; every tick logged in plain English.
- Replan from the current cell; unreachable products skipped; trapped ⇒ FAILED gracefully.
- **Visual:** Observe–Decide–Act flowchart + screenshot of the orange reroute with the R3 log line.
- **Notes:** walk through one R3 example from preset 2.

### 8 · Results
- Empirical complexity: log-log slopes (BFS ≈ 1, Dijkstra/A* ≈ 1 + log factor).
- BFS excess cost on weighted grids; A* == Dijkstra cost.
- Replanning cost vs number of obstacle events.
- **Visual:** `time_vs_size.png`, `bfs_suboptimality.png`, `replanning.png`.
- **Notes:** read the slope numbers from `bench/results/SUMMARY.md`.

### 9 · Edge cases & testing
- 71 pytest tests (< 10 s): DS, 200-grid property tests, tour inequalities, all 8 presets, API 400s, purity.
- Edge cases: unreachable product, trapped robot, empty order, product on station, src == dst, 1×N corridor.
- Determinism: same seed ⇒ identical trajectory and log.
- **Visual:** terminal screenshot of `pytest` + purity checker output.
- **Notes:** "Our build fails automatically if anyone uses a built-in shortcut."

### 10 · Demo & conclusion
- Live: preset 1 → Compare tab → preset 2 replan + live obstacle → preset 3 edge case → benchmarks.
- Takeaways: correct, honest, visible, measured.
- Next: multi-robot, D* Lite, time windows.
- **Visual:** app screenshot; QR/URL not needed (runs offline).
- **Notes:** switch to the browser; follow `docs/DEMO_SCRIPT.md`.
