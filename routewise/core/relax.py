"""INITIALIZE-SINGLE-SOURCE and RELAX (from-scratch zone).

Lecture 12 "DFS Applications and Shortest Path Algorithms" / CLRS §24: "All the
shortest-paths algorithms start with INITIALIZE-SINGLE-SOURCE", and both Dijkstra and
Bellman-Ford change d[] only through RELAX.

    INITIALIZE-SINGLE-SOURCE(G, s):
        for each v in V: v.d = INF, v.pi = NIL
        s.d = 0
    RELAX(u, v, w):
        if v.d > u.d + w(u, v):
            v.d = u.d + w(u, v); v.pi = u

Edge weight on the grid: w(u, v) = (cost[u] + cost[v]) / 2 (symmetric, always >= 1 > 0,
so Dijkstra's "no negative edges" condition holds).
"""
from __future__ import annotations

from .grid import Grid
from .search_result import INF

NIL = -1


def initialize_single_source(n: int, s: int) -> tuple[list[float], list[int]]:
    """Return (d, pi) with d[v] = INF, pi[v] = NIL for all v and d[s] = 0. O(V)."""
    d = [INF] * n
    pi = [NIL] * n
    if 0 <= s < n:
        d[s] = 0.0
    return d, pi


def weight(grid: Grid, u: int, v: int) -> float:
    """w(u, v) for neighbouring cells. O(1)."""
    c = grid.cost
    return (c[u] + c[v]) / 2.0


def relax(u: int, v: int, w: float, d: list[float], pi: list[int]) -> bool:
    """RELAX(u, v, w). Returns True when d[v] improved. O(1)."""
    nd = d[u] + w
    if d[v] > nd:
        d[v] = nd
        pi[v] = u
        return True
    return False
