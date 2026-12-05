"""A* search (from-scratch zone) = Dijkstra + a heuristic "guess" of the remaining cost.

A* is the same loop as Dijkstra (Lecture 12). The only difference is the key used in the
min-heap:

    Dijkstra:  key(v) = d[v]                 (cost from start to v)
    A*:        key(v) = d[v] + h(v)          (cost so far + estimated cost to the goal)

    A*(G, w, s, goal):
        INITIALIZE-SINGLE-SOURCE(G, s)
        closed = {};  Q = {s} with key h(s)
        while Q != {}:
            u = EXTRACT-MIN(Q)
            if u == goal: return path
            closed = closed + {u}
            for each v in G.Adj[u]:
                if RELAX(u, v, w): insert v into Q with key d[v] + h(v)

Heuristic: h(v) = Manhattan distance(v, goal) * cheapest edge cost.
Every step moves exactly one cell and costs at least the cheapest edge, so h never
over-estimates the real cost ("admissible"). That is why A* still finds the optimal path,
while expanding far fewer cells than Dijkstra because it heads towards the goal.

Weighted A* (weight > 1): key = d[v] + weight * h(v). Faster, but no longer guaranteed
optimal.

Ties: when two cells have the same key we take the one with the larger d (closer to the
goal), then the one inserted first.
"""
from __future__ import annotations

from .grid import Grid
from .min_heap import MinHeap
from .path_utils import reconstruct
from .relax import initialize_single_source, relax
from .relax import weight as edge_weight
from .search_result import SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    """A cell can be used if it is floor and not blocked."""
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def heuristic(grid: Grid, v: int, goal: int, scale: float) -> float:
    """h(v) = |row(v) - row(goal)| + |col(v) - col(goal)|, times scale. O(1)."""
    return grid.manhattan(v, goal) * scale


def astar(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None,
          weight: float = 1.0, min_cost: float | None = None) -> SearchResult:
    """A* shortest path. Worst case O((V + E) log V), usually far fewer expansions. Space O(V).

    weight > 1 gives Weighted A*. min_cost skips the O(V) scan for the
    cheapest edge cost.
    """
    res = SearchResult(algorithm="astar" if weight == 1.0 else "weighted_astar")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res

    cheapest = min_cost if min_cost is not None else grid.min_edge_cost()
    scale = cheapest * weight

    d, pi = initialize_single_source(grid.n, src)   # d[] is called g[] in many A* books
    closed = [False] * grid.n
    q = MinHeap()
    counter = 0
    q.min_heap_insert(heuristic(grid, src, dst, scale), (0.0, counter), src)
    res.nodes_generated = 1
    res.max_frontier = 1

    while not q.is_empty():
        _, _, u = q.heap_extract_min()              # u = cell with smallest d + h
        if closed[u]:
            continue                                # old copy of u: skip it
        closed[u] = True
        res.expansion_order.append(u)
        res.nodes_expanded += 1

        if u == dst:
            res.found = True
            res.path = reconstruct(pi, dst)
            res.cost = d[dst]
            return res

        for v in grid.neighbors(u):
            if closed[v] or not _open(grid, v, blocked):
                continue
            if relax(u, v, edge_weight(grid, u, v), d, pi):  # same RELAX as Dijkstra
                counter += 1
                key = d[v] + heuristic(grid, v, dst, scale)
                q.min_heap_insert(key, (-d[v], counter), v)
                res.nodes_generated += 1

        if len(q) > res.max_frontier:
            res.max_frontier = len(q)

    res.reason = "no path exists"
    return res
