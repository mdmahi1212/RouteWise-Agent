"""CLI fallback (demo insurance): run a layout in the terminal and print everything.

python -m routewise.cli --layout layouts/blocked_aisle.txt --algo astar --strategy 2opt --sensor 1
python -m routewise.cli --preset blocked_aisle
"""
from __future__ import annotations

import argparse
import json
import sys

from routewise.core.grid import BLOCKED, SHELF, WALL
from routewise.core.path_utils import move_letter
from routewise.core.search import ALGORITHMS
from routewise.core.simulation import Simulation
from routewise.core.tour import STRATEGIES
from routewise.io.layout_io import parse_any
from routewise.io.presets import PRESETS, load_preset

ARROW = {"U": "^", "R": ">", "D": "v", "L": "<"}


def render(sim: Simulation, path: list[int]) -> str:
    g = sim.world.grid
    a = sim.agent
    cells = []
    for cid in range(g.n):
        t = g.cell_type[cid]
        cells.append({SHELF: "#", WALL: "X", BLOCKED: "%"}.get(t, "." if g.cost[cid] == 1 else str(g.cost[cid])))
    for i in range(len(path) - 1):
        cells[path[i]] = ARROW[move_letter(g, path[i], path[i + 1])]
    cells[sim.world.station] = "H"
    for p in a.products:
        cells[p.cell] = p.label if p.status != "UNREACHABLE" else "!"
    cells[a.pos] = "@"
    return "\n".join(" ".join(cells[r * g.cols:(r + 1) * g.cols]) for r in range(g.rows))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RouteWise-Agent CLI")
    ap.add_argument("--layout", help="path to a .txt or .json layout")
    ap.add_argument("--preset", choices=[k for k, _ in PRESETS])
    ap.add_argument("--algo", default="astar", choices=ALGORITHMS)
    ap.add_argument("--strategy", default="2opt", choices=STRATEGIES)
    ap.add_argument("--sensor", type=int, default=1, choices=(1, 2, 3))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--verbose", action="store_true", help="print every log line (incl. moves)")
    args = ap.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if args.layout:
        with open(args.layout, encoding="utf-8") as fh:
            raw = fh.read()
        w = parse_any(json.loads(raw) if args.layout.endswith(".json") else raw)
    else:
        w = load_preset(args.preset or "normal_pick_run")
    try:
        sim = Simulation(w, args.algo, args.strategy, args.sensor, args.seed)
    except ValueError as exc:
        print(f"Invalid layout: {exc}")
        return 2
    a = sim.agent
    print(f"=== RouteWise-Agent CLI — {w.name or args.layout} ===")
    print("Initial plan (arrows = first leg):")
    print(render(sim, a.path))
    print("\nTour comparison:")
    for t in a.comparison:
        print(f"  {t.strategy:8} cost {t.cost:8g}  order {'→'.join(a.tour_labels[i] for i in t.order)}")
    sim.run_to_end()
    print("\nDecision log (condensed):" if not args.verbose else "\nDecision log:")
    for e in a.log:
        if args.verbose or e.rule != "R7":
            print(f"  t={e.tick:4} {e.phase:7} {e.rule:5} {e.message}")
    print("\nFinal state (trajectory):")
    print(render(sim, a.trajectory))
    print(f"\nState: {a.state} | ticks {sim.tick} | distance {a.distance:g} | replans {a.replans} | "
          f"nodes expanded {a.nodes_expanded_total} | extra distance {a.extra_distance:g}")
    print(f"Products: " + ", ".join(f"{p.label}={p.status}" for p in a.products))
    print(f"Banner: [{a.banner_level}] {a.banner_text}")
    return 0 if a.state == "DONE" else 1


if __name__ == "__main__":
    sys.exit(main())
