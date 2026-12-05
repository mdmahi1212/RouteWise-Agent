"""Dijkstra's algorithm with a binary min-heap and lazy deletion (from-scratch zone)."""
from __future__ import annotations

from .grid import Grid
from .min_heap import IndexedMinHeap, MinHeap
from .path_utils import reconstruct
from .search_result import INF, SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def dijkstra(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Single-target weighted shortest path; stops when dst is popped.

    Time O((V + E) log V) = O(V log V) on a grid. Space O(V + E).
    Stale heap entries are skipped with closed[] (lazy deletion).
    """
    res = SearchResult(algorithm="dijkstra")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    if src == dst:
        res.found, res.path, res.cost = True, [src], 0.0
        res.nodes_expanded = 1
        res.expansion_order = [src]
        return res

    n = grid.n
    dist = [INF] * n
    parent = [-1] * n
    closed = [False] * n
    heap = MinHeap()
    counter = 0
    dist[src] = 0.0
    heap.push(0.0, counter, src)
    res.nodes_generated = 1
    res.max_frontier = 1
    order = res.expansion_order
    cost = grid.cost
    while not heap.is_empty():
        d, _tb, u = heap.pop()
        if closed[u]:
            continue  # stale entry (lazy deletion)
        closed[u] = True
        order.append(u)
        res.nodes_expanded += 1
        if u == dst:
            res.found = True
            res.path = reconstruct(parent, dst)
            res.cost = d
            return res
        cu = cost[u]
        for v in grid.neighbors(u):
            if closed[v] or (blocked is not None and blocked[v]):
                continue
            nd = d + (cu + cost[v]) / 2.0
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                counter += 1
                heap.push(nd, counter, v)
                res.nodes_generated += 1
        if len(heap) > res.max_frontier:
            res.max_frontier = len(heap)
    res.reason = "no path exists"
    return res


def dijkstra_all(grid: Grid, src: int, blocked: list[bool] | None = None) -> tuple[list[float], list[int]]:
    """Distances and parents from src to EVERY cell (no early exit).

    Time O(V log V) on a grid. Space O(V). Unreachable cells keep dist = INF.
    """
    n = grid.n
    dist = [INF] * n
    parent = [-1] * n
    if not _open(grid, src, blocked):
        return dist, parent
    closed = [False] * n
    heap = MinHeap()
    counter = 0
    dist[src] = 0.0
    heap.push(0.0, counter, src)
    cost = grid.cost
    while not heap.is_empty():
        d, _tb, u = heap.pop()
        if closed[u]:
            continue
        closed[u] = True
        cu = cost[u]
        for v in grid.neighbors(u):
            if closed[v] or (blocked is not None and blocked[v]):
                continue
            nd = d + (cu + cost[v]) / 2.0
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                counter += 1
                heap.push(nd, counter, v)
    return dist, parent


def dijkstra_indexed(grid: Grid, src: int, dst: int) -> SearchResult:
    """Extension: Dijkstra with an indexed heap and true decrease-key.

    Same O((V + E) log V) bound; the heap holds at most V entries.
    """
    res = SearchResult(algorithm="dijkstra_indexed")
    if not _open(grid, src, None) or not _open(grid, dst, None):
        res.reason = "start or goal is not walkable"
        return res
    n = grid.n
    dist = [INF] * n
    parent = [-1] * n
    closed = [False] * n
    heap = IndexedMinHeap(n)
    dist[src] = 0.0
    heap.push(src, 0.0)
    cost = grid.cost
    while not heap.is_empty():
        d, u = heap.pop()
        closed[u] = True
        res.nodes_expanded += 1
        if u == dst:
            res.found, res.cost = True, d
            res.path = reconstruct(parent, dst)
            return res
        cu = cost[u]
        for v in grid.neighbors(u):
            if closed[v]:
                continue
            nd = d + (cu + cost[v]) / 2.0
            if nd < dist[v]:
                parent[v] = u
                if heap.contains(v):
                    heap.decrease_key(v, nd)
                else:
                    heap.push(v, nd)
                    res.nodes_generated += 1
                dist[v] = nd
    res.reason = "no path exists"
    return res
