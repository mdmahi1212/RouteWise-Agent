"""Depth-first search (from-scratch zone) — Lecture 11 "Elementary Graph Algorithms (II)" /
CLRS §22.3. Included to SHOW why DFS is not a shortest-path algorithm.

    DFS-VISIT(G, u):
        time = time + 1; u.d = time; u.color = GRAY      # discovered
        for each v in G.Adj[u]:
            if v.color == WHITE: v.pi = u; DFS-VISIT(G, v)
        u.color = BLACK; time = time + 1; u.f = time      # finished

The lecture version is recursive. A 60 x 60 warehouse can need thousands of nested calls
(more than Python's recursion limit), so we run the same procedure with our own Stack
(stack.py): the stack holds (u, index of the next neighbour to try), which is exactly the
state a recursive call would keep. Discovery/finish times d[] and f[] are recorded.

DFS from the robot stops as soon as the goal is discovered and returns the tree path
s -> ... -> goal. That path is VALID but usually much longer than the BFS/Dijkstra path:
DFS goes deep along the first neighbour (Up, Right, Down, Left) instead of spreading out
in waves. Time O(V + E) = O(V) on a grid, space O(V).
"""
from __future__ import annotations

from .grid import Grid
from .path_utils import path_cost, reconstruct
from .search_result import INF, SearchResult
from .stack import Stack

WHITE, GRAY, BLACK = 0, 1, 2
NIL = -1


def _open(grid: Grid, cid: int, blocked: list[bool] | None) -> bool:
    return grid.cell_type[cid] == 0 and (blocked is None or not blocked[cid])


def dfs(grid: Grid, src: int, dst: int, blocked: list[bool] | None = None) -> SearchResult:
    """DFS-VISIT from src until dst is discovered. O(V + E) time, O(V) space."""
    res = SearchResult(algorithm="dfs")
    if not _open(grid, src, blocked) or not _open(grid, dst, blocked):
        res.reason = "start or goal is not walkable"
        return res
    n = grid.n
    color = [WHITE] * n
    pi = [NIL] * n
    d = [0] * n  # discovery time
    f = [0] * n  # finish time
    time = 1
    color[src] = GRAY
    d[src] = time
    stack = Stack(64)
    stack.push((src, 0))
    order = res.expansion_order
    order.append(src)
    res.nodes_expanded = 1
    res.nodes_generated = 1
    res.max_frontier = 1
    while not stack.is_empty():
        u, k = stack.pop()
        if u == dst:
            path = reconstruct(pi, dst)
            res.found, res.path = True, path
            res.cost = path_cost(grid, path)
            return res
        adj = grid.neighbors(u)
        while k < len(adj):  # next WHITE neighbour of u
            v = adj[k]
            k += 1
            if color[v] == WHITE and (blocked is None or not blocked[v]):
                stack.push((u, k))     # come back to u later (like returning from the call)
                pi[v] = u
                time += 1
                d[v] = time
                color[v] = GRAY
                stack.push((v, 0))     # "call" DFS-VISIT(G, v)
                order.append(v)
                res.nodes_expanded += 1
                res.nodes_generated += 1
                break
        else:
            color[u] = BLACK           # every neighbour explored: u is finished
            time += 1
            f[u] = time
        if len(stack) > res.max_frontier:
            res.max_frontier = len(stack)
    res.cost = INF
    res.reason = "no path exists"
    return res
