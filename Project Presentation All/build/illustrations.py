"""Illustrations for the preparation guide, drawn with matplotlib.
BFS / Dijkstra / A* panels use the project's own functions on a small grid."""
import sys, os
sys.path.insert(0, sys.argv[1])
OUT = sys.argv[2]
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch, Circle
from src.warehouse.grid import WarehouseGrid
from src.warehouse.graph import WarehouseGraph
from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.algorithms.astar import astar

NAVY, ORANGE, BLUE, PURPLE, GREEN, GREY = "#14315F", "#F76707", "#1C7ED6", "#7048E8", "#0CA678", "#9AA3B0"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "axes.edgecolor": "#C9CED6"})

def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)

# A small warehouse: 9 x 12 with two shelf blocks.
R, C = 9, 12
grid = WarehouseGrid(R, C)
shelves = [(r, c) for r in range(2, 7) for c in (3, 4, 7, 8) if r != 4]
for r, c in shelves:
    grid.add_shelf(r, c)
S, G = (4, 0), (1, 11)
grid.set_start(*S)
graph = WarehouseGraph(grid)

def draw_grid(ax, explored=None, path=None, color=BLUE, labels=None, title=""):
    ax.set_xlim(0, C); ax.set_ylim(R, 0); ax.set_aspect("equal"); ax.axis("off")
    order = {}
    if explored:
        for i, v in enumerate(explored):
            order[graph.vertex_to_coordinate(v)] = i
    n = max(len(order), 1)
    for r in range(R):
        for c in range(C):
            if (r, c) in shelves:
                fc = NAVY
            elif (r, c) in order:
                t = order[(r, c)] / n
                fc = matplotlib.colors.to_hex(matplotlib.colors.to_rgb(color) + ()) if False else None
                base = matplotlib.colors.to_rgb(color)
                light = (0.93, 0.95, 0.98)
                k = 0.85 - 0.6 * t
                fc = tuple(light[j] * (1 - k) + base[j] * k for j in range(3))
            else:
                fc = "#F7F8FA"
            ax.add_patch(Rectangle((c, r), 1, 1, facecolor=fc, edgecolor="white", lw=1.5))
            if labels and (r, c) in labels:
                ax.text(c + .5, r + .5, labels[(r, c)], ha="center", va="center", fontsize=8, color="#1B2230")
    if path:
        xs = [c + .5 for r, c in path]; ys = [r + .5 for r, c in path]
        ax.plot(xs, ys, color=ORANGE, lw=3, solid_capstyle="round")
    for (r, c), t in ((S, "S"), (G, "G")):
        ax.add_patch(Circle((c + .5, r + .5), .38, color=ORANGE if t == "G" else NAVY))
        ax.text(c + .5, r + .5, t, color="white", ha="center", va="center", fontweight="bold")
    if title:
        ax.set_title(title, fontsize=12, color="#1B2230", loc="left")

# 1. Grid as a graph.
fig, ax = plt.subplots(figsize=(7, 4.6))
draw_grid(ax)
for r in range(R):
    for c in range(C):
        if (r, c) in shelves: continue
        for dr, dc in ((0, 1), (1, 0)):
            rr, cc = r + dr, c + dc
            if rr < R and cc < C and (rr, cc) not in shelves:
                ax.plot([c + .5, cc + .5], [r + .5, rr + .5], color="#B8BFCB", lw=.8, zorder=0.5)
        ax.add_patch(Circle((c + .5, r + .5), .08, color=GREY, zorder=1))
save(fig, "grid_graph.png")

# 2-4. BFS / Dijkstra / A* on the same grid (real outputs).
res = {}
for name, fn, col in (("BFS", bfs, BLUE), ("Dijkstra", dijkstra, PURPLE), ("A*", astar, GREEN)):
    path, dist, explored = fn(graph, S, G)
    res[name] = (path, dist, explored, col)
fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
for ax, (name, (path, dist, explored, col)) in zip(axes, res.items()):
    draw_grid(ax, explored, path, col, title=f"{name}: {len(explored)} cells explored, path length {dist}")
fig.text(0.01, -0.02, "Darker = explored earlier. Same shortest path length for all three; A* explores the fewest cells because it is pulled toward G.", fontsize=10)
save(fig, "search_compare.png")
with open(os.path.join(OUT, "search_numbers.txt"), "w") as f:
    for name, (path, dist, explored, _) in res.items():
        f.write(f"{name} {len(explored)} {dist}\n")

# BFS distance labels.
dist_label = {}
from collections import deque
q = deque([S]); d = {S: 0}
while q:
    cur = q.popleft()
    for v in graph.neighbors(graph.coordinate_to_vertex(*cur)):
        cc = graph.vertex_to_coordinate(v)
        if cc not in d:
            d[cc] = d[cur] + 1; q.append(cc)
fig, ax = plt.subplots(figsize=(7, 4.6))
draw_grid(ax, labels={k: str(v) for k, v in d.items() if k not in (S, G)})
for (r, c), v in d.items():
    if (r, c) in (S, G): continue
    ax.add_patch(Rectangle((c, r), 1, 1, facecolor=BLUE, alpha=max(0.06, 0.55 - v * 0.035), edgecolor="none"))
save(fig, "bfs_rings.png")

# A* g/h/f on a few cells.
fig, ax = plt.subplots(figsize=(7, 4.6))
draw_grid(ax, res["A*"][2], res["A*"][0], GREEN)
for (r, c) in [(4, 1), (3, 2), (5, 2), (1, 5), (7, 5)]:
    g = d[(r, c)]; h = abs(r - G[0]) + abs(c - G[1])
    ax.text(c + .5, r + .5, f"g{g}\nh{h}\nf{g+h}", ha="center", va="center", fontsize=6.5, color="#1B2230")
save(fig, "astar_fgh.png")

# 5. Data structures: circular queue, min-heap, hash map.
fig, axes = plt.subplots(1, 3, figsize=(15, 3.6))
ax = axes[0]; ax.axis("off"); ax.set_xlim(0, 8); ax.set_ylim(0, 3.2)
vals = [None, None, "v7", "v9", "v12", None, None, None]
for i, v in enumerate(vals):
    ax.add_patch(Rectangle((i, 1), 1, 1, facecolor="#E7F1FB" if v else "#F7F8FA", edgecolor=BLUE))
    if v: ax.text(i + .5, 1.5, v, ha="center", va="center")
    ax.text(i + .5, .7, str(i), ha="center", fontsize=8, color=GREY)
ax.annotate("front", (2.5, 2), (2.5, 2.8), ha="center", arrowprops=dict(arrowstyle="->", color=NAVY))
ax.annotate("rear", (5.5, 2), (5.5, 2.8), ha="center", arrowprops=dict(arrowstyle="->", color=ORANGE))
ax.set_title("Queue: circular array. rear = (rear + 1) mod capacity", fontsize=11, loc="left")
ax = axes[1]; ax.axis("off"); ax.set_xlim(0, 8); ax.set_ylim(0, 3.4); ax.set_aspect("equal")
pts = [(4, 2.9, 3), (2, 1.9, 5), (6, 1.9, 4), (1, .8, 8), (3, .8, 6), (5, .8, 7), (7, .8, 9)]
for a, b in ((0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)):
    ax.plot([pts[a][0], pts[b][0]], [pts[a][1], pts[b][1]], color="#B8BFCB")
for i, (x, y, v) in enumerate(pts):
    ax.add_patch(Circle((x, y), .32, color=PURPLE if i == 0 else "#C8BCF5"))
    ax.text(x, y, str(v), ha="center", va="center", color="white" if i == 0 else "#1B2230", fontweight="bold")
ax.set_title("MinHeap: parent ≤ children. Array [3,5,4,8,6,7,9]", fontsize=11, loc="left")
ax = axes[2]; ax.axis("off"); ax.set_xlim(0, 8); ax.set_ylim(0, 3.4)
chains = [["17→4"], [], ["33→9", "1→2"], ["50→6"]]
for i, ch in enumerate(chains):
    y = 2.8 - i * .75
    ax.add_patch(Rectangle((0, y - .3), .9, .6, facecolor="#E6F6F0", edgecolor=GREEN))
    ax.text(.45, y, str(i), ha="center", va="center")
    for j, e in enumerate(ch):
        x = 1.5 + j * 2.1
        ax.add_patch(Rectangle((x, y - .27), 1.6, .54, facecolor="white", edgecolor=GREEN))
        ax.text(x + .8, y, e, ha="center", va="center", fontsize=10)
        ax.annotate("", (x, y), (x - .6 if j == 0 else x - .5, y), arrowprops=dict(arrowstyle="->", color=GREY))
ax.set_title("HashMap: buckets with chains (key→value)", fontsize=11, loc="left")
save(fig, "data_structures.png")

# 6. Nearest Neighbor and 2-opt.
P = {"H": (0, 2), "A": (2, 3.4), "B": (5, .6), "C": (5, 3.4), "D": (2, .6)}
def tour(ax, order, color, title):
    ax.axis("off"); ax.set_xlim(-.6, 5.8); ax.set_ylim(-.2, 4.2); ax.set_aspect("equal")
    for a, b in zip(order, order[1:]):
        ax.annotate("", P[b], P[a], arrowprops=dict(arrowstyle="-|>", color=color, lw=2.2, shrinkA=13, shrinkB=13))
    for k, (x, y) in P.items():
        ax.add_patch(Circle((x, y), .33, color=NAVY if k == "H" else "#B07A43"))
        ax.text(x, y, k, ha="center", va="center", color="white", fontweight="bold")
    ax.set_title(title, fontsize=11, loc="left")
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
tour(axes[0], ["H", "A", "B", "C", "D", "H"], ORANGE, "Before: H→A→B→C→D→H (legs A–B and C–D cross)")
tour(axes[1], ["H", "A", "C", "B", "D", "H"], GREEN, "After 2-opt: reverse B…C → H→A→C→B→D→H")
save(fig, "two_opt.png")

fig, ax = plt.subplots(figsize=(6.5, 4))
ax.axis("off"); ax.set_xlim(-.5, 6.2); ax.set_ylim(-.5, 4.3); ax.set_aspect("equal")
Hh = (0, 2); pts = {"A": (2, 3.5), "B": (5.4, 3.2), "C": (4.6, .3)}
dd = {"A": 4, "B": 7, "C": 9}
for k, p in pts.items():
    ax.plot([Hh[0], p[0]], [Hh[1], p[1]], color=ORANGE if k == "A" else "#B8BFCB", lw=3 if k == "A" else 1.4, ls="-" if k == "A" else "--")
    ax.text((Hh[0] + p[0]) / 2 + (-.35 if k == "A" else 0), (Hh[1] + p[1]) / 2 + (.25 if k == "A" else .2), f"{dd[k]} steps", color=ORANGE if k == "A" else GREY, fontsize=10, ha="center")
for k, (x, y) in {"H": Hh, **pts}.items():
    ax.add_patch(Circle((x, y), .32, color=NAVY if k == "H" else ("#F76707" if k == "A" else "#B07A43")))
    ax.text(x, y, k, ha="center", va="center", color="white", fontweight="bold")
save(fig, "nearest_neighbor.png")

# 7. Greedy insertion.
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.axis("off"); ax.set_xlim(-.5, 10); ax.set_ylim(-.6, 3.6); ax.set_aspect("equal")
def node(x, y, t, c):
    ax.add_patch(Circle((x, y), .3, color=c)); ax.text(x, y, t, ha="center", va="center", color="white", fontweight="bold", fontsize=13)
ax.plot([0, 3, 6], [2.6, 2.6, 2.6], color=ORANGE, lw=2); node(0, 2.6, "R1", ORANGE); node(3, 2.6, "a", "#B07A43"); node(6, 2.6, "H1", ORANGE)
ax.plot([0, 2.5], [.4, .4], color=BLUE, lw=2); node(0, .4, "R2", BLUE); node(2.5, .4, "H2", BLUE)
node(4.6, 1.5, "p", PURPLE)
ax.plot([3, 4.6, 6], [2.6, 1.5, 2.6], color=PURPLE, ls="--"); ax.plot([0, 4.6, 2.5], [.4, 1.5, .4], color=PURPLE, ls="--")
ax.text(6.9, 2.6, "Robot 1: tour 12, insert p → 14", va="center", fontsize=13)
ax.text(6.9, 1.6, "Robot 2: tour 4, insert p → 9", va="center", fontsize=13)
ax.text(6.9, .6, "Fleet finish: 14 vs max(12, 9) = 12\n→ give p to Robot 2", va="center", fontsize=13, color="#087F5B", fontweight="bold")
save(fig, "greedy_insertion.png")

# 8. Space-time A* at a crossing.
fig, axes = plt.subplots(1, 3, figsize=(11, 3.6))
ticks = [((0, 1), (1, 0), ""), ((1, 1), (1, 0), "R2 waits"), ((2, 1), (1, 1), "R2 enters")]
for i, (ax, (r1, r2, note)) in enumerate(zip(axes, ticks)):
    ax.set_xlim(0, 3); ax.set_ylim(3, 0); ax.set_aspect("equal"); ax.axis("off")
    for r in range(3):
        for c in range(3):
            ax.add_patch(Rectangle((c, r), 1, 1, facecolor=NAVY if (r != 1 and c != 1) else "#F7F8FA", edgecolor="#D2D7DF"))
    for (r, c), t, col in ((r1, "R1", ORANGE), (r2, "R2", BLUE)):
        ax.add_patch(Circle((c + .5, r + .5), .33, color=col)); ax.text(c + .5, r + .5, t, color="white", ha="center", va="center", fontweight="bold")
    ax.set_title(f"Tick {i}  {note}", fontsize=11, loc="left")
save(fig, "space_time.png")

# 9. Pipeline.
fig, ax = plt.subplots(figsize=(13, 2.4)); ax.axis("off"); ax.set_xlim(0, 13); ax.set_ylim(0, 2.4)
steps = ["Layout from\nbrowser", "Grid → graph", "Distances\n(BFS / Dijkstra / A*)\ncached", "Assign pickups\n(greedy insertion /\nNearest Neighbor)", "Improve tours\n(2-opt, optional)", "Schedule moves\n(space-time A*)", "Animate in\n3D / 2D"]
for i, t in enumerate(steps):
    x = .1 + i * 1.84
    ax.add_patch(Rectangle((x, .5), 1.6, 1.4, facecolor="#F3F5F8", edgecolor=NAVY))
    ax.text(x + .8, 1.2, t, ha="center", va="center", fontsize=9.5)
    if i < len(steps) - 1:
        ax.annotate("", (x + 1.82, 1.2), (x + 1.62, 1.2), arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.8))
save(fig, "pipeline.png")
print("done")
