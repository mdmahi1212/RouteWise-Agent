"""Algorithm dispatcher: pick BFS / Dijkstra / A* / Weighted A* by name."""
from __future__ import annotations

from .astar import astar
from .bfs import bfs
from .dijkstra import dijkstra
from .grid import Grid
from .search_result import SearchResult

ALGORITHMS = ("bfs", "dijkstra", "astar", "weighted_astar")


def run_search(grid: Grid, src: int, dst: int, algorithm: str,
               blocked: list[bool] | None = None) -> SearchResult:
    """Run the named algorithm. Complexity is that of the chosen algorithm."""
    if algorithm == "bfs":
        return bfs(grid, src, dst, blocked)
    if algorithm == "dijkstra":
        return dijkstra(grid, src, dst, blocked)
    if algorithm == "astar":
        return astar(grid, src, dst, blocked)
    if algorithm == "weighted_astar":
        return astar(grid, src, dst, blocked, weight=1.5)
    raise ValueError(f"unknown algorithm '{algorithm}'")
