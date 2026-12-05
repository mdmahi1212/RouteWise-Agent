# Architecture

```mermaid
flowchart LR
  subgraph Browser["Frontend (HTML + canvas + ES modules, offline)"]
    UI[main.js / editor.js / player.js / panels.js]
    CMP[compare.js]
    BEN[bench.js + charts.js]
    R[renderer.js]
  end
  subgraph Server["Flask API (routewise/api) — shell zone"]
    API[server.py endpoints]
    SER[serialize.py]
    IO[io/layout_io.py + presets.py]
  end
  subgraph Core["routewise/core — FROM-SCRATCH zone (purity-checked)"]
    SIM[simulation.py\nworld + events]
    AG[agent.py\nObserve-Decide-Act]
    PF[bfs.py / dijkstra.py / astar.py\nsearch.py, path_utils.py]
    TOUR[distance_matrix.py\ntour.py]
    DS[fifo_queue.py / min_heap.py\nmerge_sort.py / grid.py]
  end
  UI <-->|JSON over HTTP| API
  CMP <--> API
  BEN <--> API
  API --> IO
  API --> SER
  API --> SIM
  SIM --> AG
  AG --> PF
  AG --> TOUR
  TOUR --> PF
  PF --> DS
  TOUR --> DS
  SIM --> DS
```

**Boundary rule:** JSON arrives as dicts at the API layer and is converted immediately (`io/layout_io.py`) into core
objects (`Grid`, `Warehouse`, flat lists). No dict ever enters `routewise/core/`. Core returns plain objects/lists;
`api/serialize.py` turns them into JSON. `tools/check_core_purity.py` parses every core file with `ast` and fails the
build on any `dict`/`set` literal, `sorted`, `.sort`, `heapq`, `collections`, single-argument `min`/`max`, etc.

The server is **authoritative**: the browser only renders what the server's `Simulation` reports
(positions, paths, `expansion_order`, log lines). Nothing in the UI is faked.

## World vs known map

- `Simulation.world` — the true grid; changed by scheduled events, live user clicks and the Chaos button.
- `Agent.known` — the robot's map, a copy of the initial layout; updated only by sensing cells within Manhattan
  radius `r` of the robot. **All planning uses the known map.**

## Observe → Decide → Act

```mermaid
flowchart TD
  T([tick t]) --> EV[apply world events scheduled for t]
  EV --> O[OBSERVE: sense cells within radius r\nupdate known map, collect new obstacles / cleared cells]
  O --> R1{R1: at a pending\nproduct target?}
  R1 -- yes --> PICK[PICK: mark PICKED] --> END([end tick])
  R1 -- no --> R2{R2: nothing pending\nand at station?}
  R2 -- yes --> DONE[DONE + success banner] --> END
  R2 -- no --> R8{R8 Ext: cleared cell makes an\nUNREACHABLE product reachable?}
  R8 -- yes --> REOPT[restore PENDING, re-optimise tour] --> END
  R8 -- no --> R3{R3: known obstacle on\nremaining path?}
  R3 -- yes --> RP[replan from current cell]
  RP -- path found --> END
  RP -- no path --> R4{target is a product?}
  R4 -- yes --> UNR[R4: mark UNREACHABLE,\nre-optimise remaining tour] --> ST{station reachable?}
  ST -- yes --> END
  ST -- no --> FAIL[R5: FAILED + red banner] --> END
  R4 -- no --> FAIL
  R3 -- no --> R6{R6: current leg finished?}
  R6 -- yes --> NEXT[take next tour target, plan its path] --> MV
  R6 -- no --> MV[R7 ACT: move one cell,\ndistance += edge cost]
  MV --> END
```

## Rule table

| Rule | Condition | Action | Log example |
|---|---|---|---|
| R1 | robot on its current target product, still PENDING | pick (1 tick) | `Picked product B at (2,3) (1/2 picked)` |
| R2 | no PENDING products and robot at station | DONE | `All items picked — returned to station in 42 ticks (cost 38)` |
| R3 | a newly known obstacle lies on the remaining path | replan to the current target from the current cell | `Obstacle detected at (2,12) on planned path → replanning with A* from (2,11)…` |
| R4 | replan/plan finds no path to a product | mark UNREACHABLE, rebuild distance rows from current cell, rerun strategy | `No path to product A → marked UNREACHABLE; re-optimizing…` |
| R5 | no path to the station either | FAILED (graceful stop, red banner) | `Robot trapped — no path to station` |
| R6 | current leg finished | next tour target, plan its path | `Next target: product A at (2,14) — A* path of 11 steps…` |
| R7 | otherwise | move one step along the path | `Moved R to (2,9) toward product A (5 steps left)` |
| R8 (Ext.) | a cleared cell reconnects an UNREACHABLE product | restore to PENDING, re-optimise | `Path reopened — product(s) A reachable again…` |

Safety: the robot moves at most one cell per tick and only onto cells its sensor has just confirmed are floor
(radius ≥ 1 always covers the next cell). `Simulation.step` counts invariant violations; tests assert it stays 0.
A tick limit (20·V + 200) guarantees termination.

## Request flow (one tick)

`player.js` → `POST /api/sim/step {sim_id, n}` → `Simulation.step()` → `Agent.tick()` → returns new state +
new log entries + any new `SearchResult`s (with `expansion_order`) → `renderer.js` animates the robot between cells
and fades the explored cells in their real expansion order.
