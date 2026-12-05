"""Benchmarks + empirical complexity checks (shell zone).

python bench/run_benchmarks.py --quick      (~30 s)
python bench/run_benchmarks.py --full       (several minutes)

Writes bench/results/*.csv, *.png (via plots.py) and SUMMARY.md.
Timing: perf_counter_ns, warm-up run, median of trials, GC disabled while timing.
"""
from __future__ import annotations

import argparse
import csv
import gc
import math
import os
import platform
import random
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from routewise.core.dijkstra import dijkstra, dijkstra_indexed  # noqa: E402
from routewise.core.distance_matrix import build_distance_matrix  # noqa: E402
from routewise.core.grid import FLOOR, SHELF, Event, Grid  # noqa: E402
from routewise.core.search import run_search  # noqa: E402
from routewise.core.simulation import Simulation  # noqa: E402
from routewise.core.tour import held_karp, nearest_neighbor, plan_tour, two_opt  # noqa: E402
from routewise.io.layout_io import generate_warehouse  # noqa: E402

OUT = os.path.join(ROOT, "bench", "results")
ALGOS = ("bfs", "dijkstra", "astar")


def timed(fn, *args):
    gc.disable()
    t0 = time.perf_counter_ns()
    r = fn(*args)
    dt = (time.perf_counter_ns() - t0) / 1e6
    gc.enable()
    return r, dt


def write_csv(name, rows):
    path = os.path.join(OUT, name)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote {name} ({len(rows)} rows)")


def random_obstacle_grid(rng, n, density, weighted=False):
    while True:
        g = Grid(n, n)
        for i in range(g.n):
            if rng.random() < density:
                g.cell_type[i] = SHELF
            if weighted:
                g.cost[i] = rng.randint(1, 9)
        g.cell_type[0] = g.cell_type[g.n - 1] = FLOOR
        if dijkstra(g, 0, g.n - 1).found:
            return g


def fit_slope(xs, ys):
    lx = [math.log(x) for x in xs]
    ly = [math.log(max(y, 1e-9)) for y in ys]
    mx, my = statistics.fmean(lx), statistics.fmean(ly)
    num = sum((a - mx) * (b - my) for a, b in zip(lx, ly))
    den = sum((a - mx) ** 2 for a in lx)
    return num / den if den else float("nan")


# 1 ---------------------------------------------------------------------------
def bench_pathfinding(sizes, densities, trials, rng):
    print("[1] pathfinding vs grid size")
    rows = []
    for dens in densities:
        for n in sizes:
            per = {a: {"ms": [], "exp": [], "front": []} for a in ALGOS}
            for _ in range(trials):
                g = random_obstacle_grid(rng, n, dens)
                for a in ALGOS:
                    run_search(g, 0, g.n - 1, a)  # warm-up
                    r, dt = timed(run_search, g, 0, g.n - 1, a)
                    per[a]["ms"].append(dt)
                    per[a]["exp"].append(r.nodes_expanded)
                    per[a]["front"].append(r.max_frontier)
            for a in ALGOS:
                rows.append({"n": n, "V": n * n, "density": dens, "algorithm": a,
                             "median_ms": round(statistics.median(per[a]["ms"]), 4),
                             "median_expanded": statistics.median(per[a]["exp"]),
                             "median_max_frontier": statistics.median(per[a]["front"]), "trials": trials})
            print(f"    density {dens:.2f} n={n:3d} done")
    write_csv("pathfinding_vs_size.csv", rows)
    slopes = {}
    for dens in densities:
        for a in ALGOS:
            sub = [r for r in rows if r["density"] == dens and r["algorithm"] == a]
            slopes[(dens, a)] = fit_slope([r["V"] for r in sub], [r["median_ms"] for r in sub])
    return rows, slopes


# 2 ---------------------------------------------------------------------------
def bench_weighted(trials, rng):
    print("[2] unit vs weighted: BFS suboptimality")
    rows = []
    for weighted in (False, True):
        for t in range(trials):
            g = random_obstacle_grid(rng, 40, 0.2, weighted)
            b, d = run_search(g, 0, g.n - 1, "bfs"), run_search(g, 0, g.n - 1, "dijkstra")
            rows.append({"grid": "weighted" if weighted else "unit", "trial": t, "bfs_cost": b.cost,
                         "dijkstra_cost": d.cost, "excess_pct": round(100 * (b.cost / d.cost - 1), 3)})
    write_csv("bfs_vs_dijkstra_cost.csv", rows)
    return rows


# 3 + 4 -----------------------------------------------------------------------
def bench_tours(ks, layouts, rng):
    print("[3/4] tour quality + runtime")
    rows = []
    for k in ks:
        for i in range(layouts):
            w = generate_warehouse(40, 40, seed=rng.randint(0, 10**8), n_products=k)
            pois = [w.start] + [p.cell for p in w.products] + [w.station]
            D = build_distance_matrix(w.grid, pois).D
            nodes = [j for j in range(1, len(pois) - 1) if D[0][j] != float("inf")]
            end = len(pois) - 1
            fixed = plan_tour(D, 0, nodes, end, "fixed")
            nn, t_nn = timed(nearest_neighbor, D, 0, nodes, end)
            two, t_2 = timed(two_opt, D, nn.order)
            row = {"k": k, "layout": i, "fixed": fixed.cost, "nn": nn.cost, "2opt": two.cost,
                   "nn_ms": round(t_nn, 4), "2opt_ms": round(t_nn + t_2, 4), "sweeps": two.sweeps,
                   "optimal": "", "hk_ms": ""}
            if k <= 12:
                hk, t_hk = timed(held_karp, D, 0, nodes, end)
                row["optimal"], row["hk_ms"] = hk.cost, round(t_hk, 4)
            rows.append(row)
        print(f"    k={k} done")
    write_csv("tour_quality.csv", rows)
    return rows


# 5 ---------------------------------------------------------------------------
def bench_replanning(event_counts, trials, rng):
    print("[5] replanning cost vs number of obstacle events")
    rows = []
    for ev in event_counts:
        for t in range(trials):
            w = generate_warehouse(30, 30, seed=rng.randint(0, 10**8), n_products=8)
            base = Simulation(w.copy())
            base.run_to_end()
            protected = {w.start, w.station} | {p.cell for p in w.products}
            floor = [c for c in range(w.grid.n) if w.grid.cell_type[c] == FLOOR and c not in protected]
            # put events on cells the baseline route actually uses (so they matter)
            fset = set(floor)
            route = [c for c in base.agent.trajectory if c in fset] or floor
            w.events = [Event(rng.randint(1, max(2, base.tick)), "block", rng.choice(route)) for _ in range(ev)]
            sim = Simulation(w, seed=t)
            sim.run_to_end()
            a = sim.agent
            rows.append({"events": ev, "trial": t, "state": a.state, "replans": a.replans,
                         "distance": a.distance, "baseline_distance": base.agent.distance,
                         "extra_distance": round(a.distance - base.agent.distance, 3),
                         "unreachable": sum(p.status == "UNREACHABLE" for p in a.products),
                         "nodes_expanded_total": a.nodes_expanded_total})
        print(f"    events={ev} done")
    write_csv("replanning.csv", rows)
    return rows


# 6 ---------------------------------------------------------------------------
def bench_heaps(sizes, trials, rng):
    print("[6] lazy-deletion heap vs indexed decrease-key heap (Extension)")
    rows = []
    for n in sizes:
        lazy, idx = [], []
        for _ in range(trials):
            g = random_obstacle_grid(rng, n, 0.2, weighted=True)
            dijkstra(g, 0, g.n - 1)
            lazy.append(timed(dijkstra, g, 0, g.n - 1)[1])
            idx.append(timed(dijkstra_indexed, g, 0, g.n - 1)[1])
        rows.append({"n": n, "V": n * n, "lazy_ms": round(statistics.median(lazy), 4),
                     "indexed_ms": round(statistics.median(idx), 4)})
    write_csv("heap_lazy_vs_indexed.csv", rows)
    return rows


def summary(mode, path_rows, slopes, wrows, trows, rrows, hrows, elapsed):
    def mean(xs):
        xs = [float(x) for x in xs if x != ""]
        return statistics.fmean(xs) if xs else float("nan")
    L = [f"# Benchmark summary ({mode})", "",
         f"Machine: {platform.platform()} · {platform.processor() or platform.machine()} · Python {platform.python_version()}",
         f"Generated: {time.strftime('%Y-%m-%d %H:%M')} · total runtime {elapsed:.1f} s", "",
         "## 1. Empirical complexity — log-log slope of median time vs V", "",
         "| density | BFS | Dijkstra | A* |", "|---|---|---|---|"]
    for dens in sorted({d for d, _ in slopes}):
        L.append(f"| {dens:.2f} | {slopes[(dens, 'bfs')]:.2f} | {slopes[(dens, 'dijkstra')]:.2f} | {slopes[(dens, 'astar')]:.2f} |")
    L += ["", "Expected: BFS ≈ 1 (linear, O(V)); Dijkstra/A* ≈ 1 + a small log factor (O(V log V)).", "",
          "Nodes expanded at the largest grid (median):", "", "| density | BFS | Dijkstra | A* |", "|---|---|---|---|"]
    nmax = max(r["n"] for r in path_rows)
    for dens in sorted({d for d, _ in slopes}):
        sub = {r["algorithm"]: r["median_expanded"] for r in path_rows if r["n"] == nmax and r["density"] == dens}
        L.append(f"| {dens:.2f} | {sub['bfs']:.0f} | {sub['dijkstra']:.0f} | {sub['astar']:.0f} |")
    unit = [r["excess_pct"] for r in wrows if r["grid"] == "unit"]
    wt = [r["excess_pct"] for r in wrows if r["grid"] == "weighted"]
    L += ["", "## 2. BFS path cost vs optimal (Dijkstra)", "",
          f"- unit-cost grids: mean excess {statistics.fmean(unit):.2f}% (BFS is optimal here)",
          f"- weighted grids (cost 1–9): mean excess {statistics.fmean(wt):.1f}%, max {max(wt):.1f}%", "",
          "## 3. Tour quality (40×40 warehouses)", "",
          "| k | NN vs fixed | 2-opt vs fixed | NN gap to optimal | 2-opt gap to optimal |", "|---|---|---|---|---|"]
    for k in sorted({r["k"] for r in trows}):
        sub = [r for r in trows if r["k"] == k]
        imp_nn = mean([100 * (1 - r["nn"] / r["fixed"]) for r in sub if r["fixed"]])
        imp_2 = mean([100 * (1 - r["2opt"] / r["fixed"]) for r in sub if r["fixed"]])
        if sub[0]["optimal"] != "":
            g_nn = mean([100 * (r["nn"] / r["optimal"] - 1) for r in sub if r["optimal"]])
            g_2 = mean([100 * (r["2opt"] / r["optimal"] - 1) for r in sub if r["optimal"]])
            L.append(f"| {k} | {imp_nn:.1f}% | {imp_2:.1f}% | {g_nn:.2f}% | {g_2:.2f}% |")
        else:
            L.append(f"| {k} | {imp_nn:.1f}% | {imp_2:.1f}% | — (k>12) | — (k>12) |")
    L += ["", "## 4. Tour runtime (mean ms)", "", "| k | NN | NN+2-opt | Held-Karp |", "|---|---|---|---|"]
    for k in sorted({r["k"] for r in trows}):
        sub = [r for r in trows if r["k"] == k]
        hk = mean([r["hk_ms"] for r in sub])
        L.append(f"| {k} | {mean([r['nn_ms'] for r in sub]):.3f} | {mean([r['2opt_ms'] for r in sub]):.3f} | "
                 f"{'—' if math.isnan(hk) else f'{hk:.2f}'} |")
    L += ["", "## 5. Replanning vs obstacle events (30×30, 8 products)", "",
          "| events | mean replans | mean extra distance | DONE rate |", "|---|---|---|---|"]
    for ev in sorted({r["events"] for r in rrows}):
        sub = [r for r in rrows if r["events"] == ev]
        L.append(f"| {ev} | {mean([r['replans'] for r in sub]):.2f} | {mean([r['extra_distance'] for r in sub]):.2f} | "
                 f"{100 * sum(r['state'] == 'DONE' for r in sub) / len(sub):.0f}% |")
    L += ["", "## 6. Lazy deletion vs indexed decrease-key (Extension, weighted grids)", "",
          "| n | lazy ms | indexed ms |", "|---|---|---|"]
    for r in hrows:
        L.append(f"| {r['n']} | {r['lazy_ms']} | {r['indexed_ms']} |")
    L += ["", "Plots: see the PNG files in this folder (made by bench/plots.py)."]
    with open(os.path.join(OUT, "SUMMARY.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("  wrote SUMMARY.md")


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--quick", action="store_true")
    g.add_argument("--full", action="store_true")
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()
    mode = "full" if args.full else "quick"
    rng = random.Random(args.seed)
    os.makedirs(OUT, exist_ok=True)
    t0 = time.perf_counter()
    if mode == "full":
        sizes, dens, trials = [20, 40, 60, 80, 100, 140, 200], [0.10, 0.25, 0.35], 20
        ks, layouts, evs, rtrials, htrials = [4, 6, 8, 10, 12, 20, 30], 30, [0, 1, 2, 4, 8, 16], 10, 5
    else:
        sizes, dens, trials = [20, 40, 60, 80, 100], [0.10, 0.25, 0.35], 5
        ks, layouts, evs, rtrials, htrials = [4, 6, 8, 10, 12, 20, 30], 6, [0, 1, 2, 4, 8], 4, 3
    path_rows, slopes = bench_pathfinding(sizes, dens, trials, rng)
    wrows = bench_weighted(30 if mode == "full" else 10, rng)
    trows = bench_tours(ks, layouts, rng)
    rrows = bench_replanning(evs, rtrials, rng)
    hrows = bench_heaps(sizes[:5], htrials, rng)
    summary(mode, path_rows, slopes, wrows, trows, rrows, hrows, time.perf_counter() - t0)
    from plots import make_all  # noqa: E402  (same folder)
    make_all(OUT, slopes)
    print(f"done in {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
