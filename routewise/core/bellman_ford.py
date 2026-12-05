"""Bellman-Ford (from-scratch zone) — Lecture 12 / CLRS §24.1.

    BELLMAN-FORD(G, w, s):
        INITIALIZE-SINGLE-SOURCE(G, s)
        for i = 1 to |V| - 1:
            for each edge (u, v) in G.E: RELAX(u, v, w)
        for each edge (u, v) in G.E:
            if v.d > u.d + w(u, v): return FALSE        # negative-weight cycle
        return TRUE

Every pass relaxes ALL edges, so it needs no priority queue and works with negative
weights, but costs O(V * E) instead of Dijkstra's O((V + E) log V). Our grid weights are
always >= 1, so the cycle check always passes; it is kept to match the lecture.

Standard early exit: if a whole pass changes nothing, every d[] is final (later passes
would change nothing either), so we stop. Worst case is still |V| - 1 passes.
nodes_expanded counts vertex scans (|V_open| per pass) to make the O(V * E) visible
next to Dijkstra; expansion_order lists cells in the order their d[] first became finite.
"""
from __future__ import annotations

from .grid import Grid
from .path_utils import reconstruct
from .relax import initialize_single_source, relax
from .search_result import INF, SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def bellman_ford(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Shortest path by relaxing every edge up to |V| - 1 times. O(V * E) = O(V^2) on a grid."""
    res = SearchResult(algorithm="bellman_ford")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    n = grid.n
    verts: list[int] = []  # V: walkable, unblocked cells
    for c in range(n):
        if _open(grid, c, blocked):
            verts.append(c)
    d, pi = initialize_single_source(n, src)
    cost = grid.cost
    order = res.expansion_order
    order.append(src)
    res.nodes_generated = 1
    passes = 0
    i = 1
    while i <= len(verts) - 1:
        passes += 1
        changed = False
        for u in verts:  # for each edge (u, v): every vertex u and its neighbours v
            res.nodes_expanded += 1
            if d[u] == INF:
                continue
            cu = cost[u]
            for v in grid.neighbors(u):
                if blocked is not None and blocked[v]:
                    continue
                was_inf = d[v] == INF
                if relax(u, v, (cu + cost[v]) / 2.0, d, pi):
                    changed = True
                    if was_inf:
                        order.append(v)
                        res.nodes_generated += 1
        if not changed:
            break
        i += 1
    # negative-cycle check (never triggers on our grid: all weights >= 1)
    for u in verts:
        if d[u] == INF:
            continue
        for v in grid.neighbors(u):
            if (blocked is None or not blocked[v]) and d[v] > d[u] + (cost[u] + cost[v]) / 2.0:
                res.reason = "negative-weight cycle"
                return res
    if d[dst] == INF:
        res.reason = "no path exists"
        return res
    res.found = True
    res.path = reconstruct(pi, dst)
    res.cost = d[dst]
    res.reason = f"{passes} relaxation passes over all edges"
    return res
