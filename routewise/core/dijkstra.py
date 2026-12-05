"""Dijkstra's algorithm (from-scratch zone) - Lecture 12 "Shortest Paths" / CLRS 24.3.

Slide pseudocode:

    DIJKSTRA(G, w, s):
        INITIALIZE-SINGLE-SOURCE(G, s)
        S = {}                          # vertices whose distance is final
        Q = {s}                         # min-priority queue keyed by d
        while Q != {}:
            u = EXTRACT-MIN(Q)
            S = S + {u}
            for each v in G.Adj[u]:
                RELAX(u, v, w)          # if d[v] got smaller, put v in Q

How the code matches the slide:
    d, pi       -> initialize_single_source()        (relax.py)
    S           -> in_s[]   (True when u is finished)
    Q           -> MinHeap  (min_heap.py), entries (d[v], counter, v)
    RELAX       -> relax()                           (relax.py)

"Dijkstra = weighted BFS": BFS uses a FIFO queue, Dijkstra uses a min-heap so the
closest unfinished vertex always comes out first.

One small simplification: instead of HEAP-DECREASE-KEY we simply insert v again with its
new, smaller d[v]. The old copy is skipped later because in_s[v] is already True
("lazy deletion"). The running time is the same, O((V + E) log V).
"""
from __future__ import annotations

from .grid import Grid
from .min_heap import IndexedMinHeap, MinHeap
from .path_utils import reconstruct
from .relax import initialize_single_source, relax, weight
from .search_result import SearchResult


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    """A cell can be used if it is floor and not blocked."""
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def dijkstra(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Cheapest path src -> dst. Stops as soon as dst is extracted from Q.

    Time O((V + E) log V) = O(V log V) on a grid (E <= 4V). Space O(V).
    """
    res = SearchResult(algorithm="dijkstra")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res

    d, pi = initialize_single_source(grid.n, src)   # INITIALIZE-SINGLE-SOURCE(G, s)
    in_s = [False] * grid.n                         # S = {}
    q = MinHeap()                                   # Q = {s}
    counter = 0                                     # insertion number, breaks ties
    q.min_heap_insert(0.0, counter, src)
    res.nodes_generated = 1
    res.max_frontier = 1

    while not q.is_empty():                         # while Q != {}
        du, _, u = q.heap_extract_min()             #   u = EXTRACT-MIN(Q)
        if in_s[u]:
            continue                                #   old copy of u: skip it
        in_s[u] = True                              #   S = S + {u}
        res.expansion_order.append(u)
        res.nodes_expanded += 1

        if u == dst:                                # goal finished: d[dst] is final
            res.found = True
            res.path = reconstruct(pi, dst)
            res.cost = du
            return res

        for v in grid.neighbors(u):                 #   for each v in G.Adj[u]
            if in_s[v] or not _open(grid, v, blocked):
                continue
            if relax(u, v, weight(grid, u, v), d, pi):  # RELAX(u, v, w)
                counter += 1
                q.min_heap_insert(d[v], counter, v)
                res.nodes_generated += 1

        if len(q) > res.max_frontier:
            res.max_frontier = len(q)

    res.reason = "no path exists"
    return res


def dijkstra_all(grid: Grid, src: int, blocked: list[bool] | None = None) -> tuple[list[float], list[int]]:
    """Same loop as dijkstra() but without a goal: returns d[] and pi[] for EVERY cell.

    Used to build the distance matrix. Unreachable cells keep d = INF.
    Time O(V log V) on a grid. Space O(V).
    """
    if not _open(grid, src, blocked):
        return initialize_single_source(grid.n, -1)

    d, pi = initialize_single_source(grid.n, src)
    in_s = [False] * grid.n
    q = MinHeap()
    counter = 0
    q.min_heap_insert(0.0, counter, src)

    while not q.is_empty():
        _, _, u = q.heap_extract_min()
        if in_s[u]:
            continue
        in_s[u] = True
        for v in grid.neighbors(u):
            if in_s[v] or not _open(grid, v, blocked):
                continue
            if relax(u, v, weight(grid, u, v), d, pi):
                counter += 1
                q.min_heap_insert(d[v], counter, v)
    return d, pi


def dijkstra_indexed(grid: Grid, src: int, dst: int) -> SearchResult:
    """Extension (benchmark only): Dijkstra with a real HEAP-DECREASE-KEY.

    Identical to dijkstra() except that when RELAX lowers d[v] and v is already in Q, we
    call decrease_key instead of inserting a second copy. Same O((V + E) log V) bound.
    """
    res = SearchResult(algorithm="dijkstra_indexed")
    if not _open(grid, src, None) or not _open(grid, dst, None):
        res.reason = "start or goal is not walkable"
        return res

    d, pi = initialize_single_source(grid.n, src)
    in_s = [False] * grid.n
    q = IndexedMinHeap(grid.n)
    q.push(src, 0.0)

    while not q.is_empty():
        du, u = q.pop()
        in_s[u] = True
        res.nodes_expanded += 1
        if u == dst:
            res.found, res.cost = True, du
            res.path = reconstruct(pi, dst)
            return res
        for v in grid.neighbors(u):
            if in_s[v] or not _open(grid, v, None):
                continue
            if relax(u, v, weight(grid, u, v), d, pi):
                if q.contains(v):
                    q.decrease_key(v, d[v])         # HEAP-DECREASE-KEY(Q, v, d[v])
                else:
                    q.push(v, d[v])
                    res.nodes_generated += 1

    res.reason = "no path exists"
    return res
