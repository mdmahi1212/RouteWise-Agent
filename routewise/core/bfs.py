"""Breadth-first search (from-scratch zone).

BFS is optimal only when all edges cost the same. On weighted grids it
ignores costs; we still report the REAL weighted cost of the path it finds
so it can be compared fairly with Dijkstra.
"""
from __future__ import annotations

from .fifo_queue import FifoQueue
from .grid import Grid
from .path_utils import path_cost, reconstruct
from .search_result import INF, SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def bfs(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Shortest path by number of steps.

    Time O(V + E) = O(V) on a 4-connected grid (E <= 4V). Space O(V).
    Cells are marked visited when ENQUEUED so none is queued twice.
    """
    res = SearchResult(algorithm="bfs")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    if src == dst:
        res.found, res.path, res.cost = True, [src], 0.0
        res.nodes_expanded = 1
        res.expansion_order = [src]
        return res

    n = grid.n
    visited = [False] * n
    parent = [-1] * n
    q = FifoQueue(64)
    q.enqueue(src)
    visited[src] = True
    res.nodes_generated = 1
    res.max_frontier = 1
    order = res.expansion_order
    while not q.is_empty():
        u = q.dequeue()
        order.append(u)
        res.nodes_expanded += 1
        if u == dst:
            path = reconstruct(parent, dst)
            res.found, res.path = True, path
            res.cost = path_cost(grid, path)
            return res
        for v in grid.neighbors(u):
            if not visited[v] and (blocked is None or not blocked[v]):
                visited[v] = True
                parent[v] = u
                q.enqueue(v)
                res.nodes_generated += 1
        if len(q) > res.max_frontier:
            res.max_frontier = len(q)
    res.cost = INF
    res.reason = "no path exists"
    return res
