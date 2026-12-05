"""All-pairs distances among points of interest (from-scratch zone).

POIs are [robot, product_1..product_k, station] (m = k + 2). We run
dijkstra_all ONCE from each POI (m runs, O(m * V log V) total) instead of
m^2/2 pairwise searches: one full Dijkstra yields the distance to every other
POI at once, and the parent arrays let us rebuild any leg's path lazily.
"""
from __future__ import annotations

from .dijkstra import dijkstra_all
from .grid import Grid
from .path_utils import reconstruct
from .search_result import INF


class DistanceMatrix:
    """m x m distance table D plus one parent array per POI."""

    __slots__ = ("pois", "D", "parents")

    def __init__(self, pois: list[int], D: list[list[float]], parents: list[list[int]]) -> None:
        self.pois = pois
        self.D = D
        self.parents = parents

    def path(self, i: int, j: int) -> list[int]:
        """Cell path from POI i to POI j ([] if unreachable). O(L)."""
        if self.D[i][j] == INF:
            return []
        return reconstruct(self.parents[i], self.pois[j])


def build_distance_matrix(grid: Grid, pois: list[int],
                          blocked: list[bool] | None = None) -> DistanceMatrix:
    """Build D with m Dijkstra runs. Time O(m * V log V), space O(m * V)."""
    m = len(pois)
    D: list[list[float]] = []
    parents: list[list[int]] = []
    i = 0
    while i < m:
        dist, parent = dijkstra_all(grid, pois[i], blocked)
        row = [INF] * m
        j = 0
        while j < m:
            row[j] = dist[pois[j]]
            j += 1
        D.append(row)
        parents.append(parent)
        i += 1
    return DistanceMatrix(pois, D, parents)
