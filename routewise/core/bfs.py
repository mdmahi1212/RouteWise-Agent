"""Breadth-first search (from-scratch zone).

Written like BFS(G, s) in Lecture 10 "Elementary Graph Algorithms (I)" / CLRS §22.2:
every vertex has a color (WHITE = undiscovered, GRAY = discovered and in the queue,
BLACK = finished), a distance d[v] (number of edges from s) and a predecessor pi[v].

    for each u in V - {s}: color[u] = WHITE, d[u] = INF, pi[u] = NIL
    color[s] = GRAY, d[s] = 0, pi[s] = NIL
    Q = {}; ENQUEUE(Q, s)
    while Q != {}:
        u = DEQUEUE(Q)
        for each v in G.Adj[u]:
            if color[v] == WHITE:
                color[v] = GRAY; d[v] = d[u] + 1; pi[v] = u; ENQUEUE(Q, v)
        color[u] = BLACK

The grid is the graph: vertex = walkable cell, Adj[u] = its 4 neighbours (Up, Right,
Down, Left). We stop early once the goal is dequeued. BFS is optimal only when all edges
cost the same; on weighted grids we still report the REAL weighted cost of its path so
it can be compared fairly with Dijkstra.
"""
from __future__ import annotations

from .fifo_queue import FifoQueue
from .grid import Grid
from .path_utils import path_cost, reconstruct
from .search_result import INF, SearchResult

WHITE, GRAY, BLACK = 0, 1, 2
NIL = -1


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def bfs(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """Shortest path by number of edges. Time O(V + E) = O(V) on a grid (E <= 4V). Space O(V)."""
    res = SearchResult(algorithm="bfs")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res

    n = grid.n
    color = [WHITE] * n
    d = [INF] * n
    pi = [NIL] * n
    color[src] = GRAY
    d[src] = 0
    q = FifoQueue(64)
    q.enqueue(src)
    res.nodes_generated = 1
    res.max_frontier = 1
    order = res.expansion_order
    while not q.is_empty():
        u = q.dequeue()
        order.append(u)
        res.nodes_expanded += 1
        if u == dst:  # early exit: d[dst] is final once dst leaves the queue
            path = reconstruct(pi, dst)
            res.found, res.path = True, path
            res.cost = path_cost(grid, path)
            return res
        for v in grid.neighbors(u):  # G.Adj[u]
            if color[v] == WHITE and (blocked is None or not blocked[v]):
                color[v] = GRAY
                d[v] = d[u] + 1
                pi[v] = u
                q.enqueue(v)
                res.nodes_generated += 1
        color[u] = BLACK
        if len(q) > res.max_frontier:
            res.max_frontier = len(q)
    res.cost = INF
    res.reason = "no path exists"
    return res
