"""Dijkstra's algorithm with a binary min-heap and lazy deletion (from-scratch zone).

Lecture 12 / CLRS §24.3:

    DIJKSTRA(G, w, s):
        INITIALIZE-SINGLE-SOURCE(G, s)
        S = {}                      # vertices whose shortest-path weight is final
        Q = V                       # min-priority queue keyed by d
        while Q != {}:
            u = EXTRACT-MIN(Q)
            S = S + {u}
            for each v in G.Adj[u]: RELAX(u, v, w)     # + DECREASE-KEY(Q, v, v.d)

"Essentially a weighted version of BFS": waves spread out from s in order of distance.
S is the boolean list in_s[]; Q is our own binary min-heap (min_heap.py). Instead of
DECREASE-KEY we insert a new entry and skip the stale one when it is extracted
("lazy deletion"); dijkstra_indexed() below is the version with a real DECREASE-KEY.
"""
from __future__ import annotations

from .grid import Grid
from .min_heap import IndexedMinHeap, MinHeap
from .path_utils import reconstruct
from .relax import initialize_single_source, relax
from .search_result import SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def dijkstra(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Single-target weighted shortest path; stops when dst is popped.

    Time O((V + E) log V) = O(V log V) on a grid. Space O(V + E).
    Stale heap entries are skipped with in_s[] (lazy deletion).
    """
    res = SearchResult(algorithm="dijkstra")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    d, pi = initialize_single_source(grid.n, src)
    in_s = [False] * grid.n
    q = MinHeap()
    counter = 0
    q.min_heap_insert(0.0, counter, src)
    res.nodes_generated = 1
    res.max_frontier = 1
    order = res.expansion_order
    cost = grid.cost
    while not q.is_empty():
        du, _tb, u = q.heap_extract_min()
        if in_s[u]:
            continue  # stale entry (lazy deletion)
        in_s[u] = True  # S = S + {u}
        order.append(u)
        res.nodes_expanded += 1
        if u == dst:
            res.found = True
            res.path = reconstruct(pi, dst)
            res.cost = du
            return res
        cu = cost[u]
        for v in grid.neighbors(u):
            if in_s[v] or (blocked is not None and blocked[v]):
                continue
            if relax(u, v, (cu + cost[v]) / 2.0, d, pi):
                counter += 1
                q.min_heap_insert(d[v], counter, v)
                res.nodes_generated += 1
        if len(q) > res.max_frontier:
            res.max_frontier = len(q)
    res.reason = "no path exists"
    return res


def dijkstra_all(grid: Grid, src: int, blocked: list[bool] | None = None) -> tuple[list[float], list[int]]:
    """Distances and parents from src to EVERY cell (no early exit).

    Time O(V log V) on a grid. Space O(V). Unreachable cells keep dist = INF.
    """
    if not _open(grid, src, blocked):
        return initialize_single_source(grid.n, -1)
    d, pi = initialize_single_source(grid.n, src)
    in_s = [False] * grid.n
    q = MinHeap()
    counter = 0
    q.min_heap_insert(0.0, counter, src)
    cost = grid.cost
    while not q.is_empty():
        _du, _tb, u = q.heap_extract_min()
        if in_s[u]:
            continue
        in_s[u] = True
        cu = cost[u]
        for v in grid.neighbors(u):
            if in_s[v] or (blocked is not None and blocked[v]):
                continue
            if relax(u, v, (cu + cost[v]) / 2.0, d, pi):
                counter += 1
                q.min_heap_insert(d[v], counter, v)
    return d, pi


def dijkstra_indexed(grid: Grid, src: int, dst: int) -> SearchResult:
    """Extension: Dijkstra with an indexed heap and true decrease-key.

    Same O((V + E) log V) bound; the heap holds at most V entries.
    """
    res = SearchResult(algorithm="dijkstra_indexed")
    if not _open(grid, src, None) or not _open(grid, dst, None):
        res.reason = "start or goal is not walkable"
        return res
    n = grid.n
    d, pi = initialize_single_source(n, src)
    in_s = [False] * n
    q = IndexedMinHeap(n)
    q.push(src, 0.0)
    cost = grid.cost
    while not q.is_empty():
        du, u = q.pop()
        in_s[u] = True
        res.nodes_expanded += 1
        if u == dst:
            res.found, res.cost = True, du
            res.path = reconstruct(pi, dst)
            return res
        cu = cost[u]
        for v in grid.neighbors(u):
            if in_s[v]:
                continue
            if relax(u, v, (cu + cost[v]) / 2.0, d, pi):
                if q.contains(v):
                    q.decrease_key(v, d[v])  # HEAP-DECREASE-KEY
                else:
                    q.push(v, d[v])
                    res.nodes_generated += 1
    res.reason = "no path exists"
    return res
