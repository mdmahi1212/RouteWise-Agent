"""A* search with a scaled Manhattan heuristic (from-scratch zone).

h(n) = manhattan(n, goal) * min_edge_cost

Every edge costs at least min_edge_cost and every step changes the Manhattan
distance by exactly 1, so h never overestimates (admissible) and
h(u) <= c(u, v) + h(v) (consistent). Therefore the first time the goal is
popped its g-value is optimal and closed nodes never need reopening.

Heap priority: f = g + h; ties broken by LARGER g (deeper nodes first),
then by insertion counter (deterministic).

weight > 1 gives Weighted A* (f = g + w*h): faster, NOT guaranteed optimal.
"""
from __future__ import annotations

from .grid import Grid
from .min_heap import MinHeap
from .path_utils import reconstruct
from .search_result import INF, SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def astar(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None,
          weight: float = 1.0, min_cost: float | None = None) -> SearchResult:
    """A* shortest path. Worst case O((V + E) log V); usually far fewer expansions.

    Space O(V). Pass min_cost to skip the O(V) scan for the minimum cell cost.
    """
    res = SearchResult(algorithm="astar" if weight == 1.0 else "weighted_astar")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    if src == dst:
        res.found, res.path, res.cost = True, [src], 0.0
        res.nodes_expanded = 1
        res.expansion_order = [src]
        return res

    hscale = (min_cost if min_cost is not None else grid.min_edge_cost()) * weight
    cols = grid.cols
    gr, gc = divmod(dst, cols)
    n = grid.n
    g = [INF] * n
    parent = [-1] * n
    closed = [False] * n
    heap = MinHeap()
    counter = 0
    g[src] = 0.0
    sr, sc = divmod(src, cols)
    heap.push((abs(sr - gr) + abs(sc - gc)) * hscale, (0.0, counter), src)
    res.nodes_generated = 1
    res.max_frontier = 1
    order = res.expansion_order
    cost = grid.cost
    while not heap.is_empty():
        _f, _tb, u = heap.pop()
        if closed[u]:
            continue  # stale entry (lazy deletion)
        closed[u] = True
        order.append(u)
        res.nodes_expanded += 1
        if u == dst:
            res.found = True
            res.path = reconstruct(parent, dst)
            res.cost = g[u]
            return res
        gu = g[u]
        cu = cost[u]
        for v in grid.neighbors(u):
            if closed[v] or (blocked is not None and blocked[v]):
                continue
            ng = gu + (cu + cost[v]) / 2.0
            if ng < g[v]:
                g[v] = ng
                parent[v] = u
                vr = v // cols
                vc = v - vr * cols
                h = (abs(vr - gr) + abs(vc - gc)) * hscale
                counter += 1
                # tiebreak (-g, counter): larger g first, then FIFO
                heap.push(ng + h, (-ng, counter), v)
                res.nodes_generated += 1
        if len(heap) > res.max_frontier:
            res.max_frontier = len(heap)
    res.reason = "no path exists"
    return res
