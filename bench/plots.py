"""Plot benchmark CSVs to PNG (dpi 160). Called by run_benchmarks.py, or standalone:
python bench/plots.py
"""
from __future__ import annotations

import csv
import math
import os
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COL = {"bfs": "#7c3aed", "dijkstra": "#0284c7", "astar": "#0d9488", "fixed": "#64748b", "nn": "#d97706",
       "2opt": "#0d9488", "optimal": "#16a34a"}
NAME = {"bfs": "BFS", "dijkstra": "Dijkstra", "astar": "A*", "fixed": "Fixed order", "nn": "Nearest neighbour",
        "2opt": "NN + 2-opt", "optimal": "Held-Karp (optimal)"}
plt.rcParams.update({"figure.dpi": 160, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False,
                     "axes.spines.right": False, "font.size": 9})


def read(out, name):
    with open(os.path.join(out, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fit(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(max(y, 1e-9)) for y in ys]
    mx, my = statistics.fmean(lx), statistics.fmean(ly)
    den = sum((a - mx) ** 2 for a in lx)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / den if den else float("nan")


def save(fig, out, name):
    fig.tight_layout()
    fig.savefig(os.path.join(out, name))
    plt.close(fig)
    print(f"  plot {name}")


def make_all(out, slopes=None):
    rows = read(out, "pathfinding_vs_size.csv")
    dens = sorted({r["density"] for r in rows})
    mid = dens[len(dens) // 2]
    # time vs V (linear + log-log) at the middle density
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for a in ("bfs", "dijkstra", "astar"):
        sub = [r for r in rows if r["algorithm"] == a and r["density"] == mid]
        V = [int(r["V"]) for r in sub]
        ms = [float(r["median_ms"]) for r in sub]
        s = fit(V, ms)
        axes[0].plot(V, ms, "o-", color=COL[a], label=NAME[a])
        axes[1].loglog(V, ms, "o-", color=COL[a], label=f"{NAME[a]} (slope {s:.2f})")
    axes[0].set(title=f"Median search time vs V (obstacle density {float(mid):.0%})", xlabel="V = rows × cols (cells)", ylabel="time (ms)")
    axes[1].set(title="Same data, log-log — fitted slope ≈ exponent", xlabel="V (cells, log)", ylabel="time (ms, log)")
    for ax in axes:
        ax.legend()
    save(fig, out, "time_vs_size.png")
    # nodes expanded per density
    fig, axes = plt.subplots(1, len(dens), figsize=(4 * len(dens), 3.6), sharey=True)
    for ax, d in zip(axes, dens):
        for a in ("bfs", "dijkstra", "astar"):
            sub = [r for r in rows if r["algorithm"] == a and r["density"] == d]
            ax.plot([int(r["V"]) for r in sub], [float(r["median_expanded"]) for r in sub], "o-", color=COL[a], label=NAME[a])
        ax.set(title=f"Nodes expanded, density {float(d):.0%}", xlabel="V (cells)")
    axes[0].set_ylabel("median nodes expanded")
    axes[0].legend()
    save(fig, out, "nodes_expanded.png")
    # BFS vs Dijkstra cost
    w = read(out, "bfs_vs_dijkstra_cost.csv")
    fig, ax = plt.subplots(figsize=(6, 3.6))
    data = [[float(r["excess_pct"]) for r in w if r["grid"] == g] for g in ("unit", "weighted")]
    ax.boxplot(data, tick_labels=["unit-cost grids", "weighted grids (1–9)"])
    ax.set(title="BFS path cost above the optimal (Dijkstra) cost", ylabel="excess cost (%)")
    save(fig, out, "bfs_suboptimality.png")
    # tour quality
    t = read(out, "tour_quality.csv")
    ks = sorted({int(r["k"]) for r in t})
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for s in ("nn", "2opt", "optimal"):
        xs, ys = [], []
        for k in ks:
            sub = [r for r in t if int(r["k"]) == k and r[s] != ""]
            if sub:
                xs.append(k)
                ys.append(statistics.fmean(100 * (1 - float(r[s]) / float(r["fixed"])) for r in sub if float(r["fixed"])))
        axes[0].plot(xs, ys, "o-", color=COL[s], label=NAME[s])
    axes[0].set(title="Improvement over fixed (listed) order", xlabel="k products", ylabel="tour cost saved (%)")
    axes[0].legend()
    for s in ("nn", "2opt"):
        xs, ys = [], []
        for k in ks:
            sub = [r for r in t if int(r["k"]) == k and r["optimal"] != ""]
            if sub:
                xs.append(k)
                ys.append(statistics.fmean(100 * (float(r[s]) / float(r["optimal"]) - 1) for r in sub if float(r["optimal"])))
        axes[1].plot(xs, ys, "o-", color=COL[s], label=NAME[s])
    axes[1].set(title="Gap to optimal (Held-Karp), k ≤ 12", xlabel="k products", ylabel="gap (%)")
    axes[1].legend()
    save(fig, out, "tour_quality.png")
    # tour runtime
    fig, ax = plt.subplots(figsize=(6, 3.8))
    for s, col in (("nn_ms", "nn"), ("2opt_ms", "2opt"), ("hk_ms", "optimal")):
        xs, ys = [], []
        for k in ks:
            vals = [float(r[s]) for r in t if int(r["k"]) == k and r[s] != ""]
            if vals:
                xs.append(k)
                ys.append(statistics.fmean(vals))
        ax.semilogy(xs, ys, "o-", color=COL[col], label=NAME[col])
    ax.set(title="Tour algorithm runtime vs k (log scale)", xlabel="k products", ylabel="time (ms)")
    ax.legend()
    save(fig, out, "tour_runtime.png")
    # replanning
    r = read(out, "replanning.csv")
    evs = sorted({int(x["events"]) for x in r})
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.plot(evs, [statistics.fmean(float(x["replans"]) for x in r if int(x["events"]) == e) for e in evs], "o-", color="#ea580c", label="replans")
    ax2 = ax.twinx()
    ax2.plot(evs, [statistics.fmean(float(x["extra_distance"]) for x in r if int(x["events"]) == e) for e in evs], "s--", color="#0284c7", label="extra distance")
    ax.set(title="Replanning cost vs obstacle events", xlabel="number of block events", ylabel="mean replans")
    ax2.set_ylabel("mean extra distance (cost units)")
    ax.legend(loc="upper left")
    ax2.legend(loc="lower right")
    save(fig, out, "replanning.png")
    # heaps
    h = read(out, "heap_lazy_vs_indexed.csv")
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot([int(x["V"]) for x in h], [float(x["lazy_ms"]) for x in h], "o-", label="lazy deletion")
    ax.plot([int(x["V"]) for x in h], [float(x["indexed_ms"]) for x in h], "s-", label="indexed decrease-key")
    ax.set(title="Dijkstra: lazy deletion vs decrease-key heap", xlabel="V (cells)", ylabel="time (ms)")
    ax.legend()
    save(fig, out, "heap_comparison.png")


if __name__ == "__main__":
    make_all(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"))
