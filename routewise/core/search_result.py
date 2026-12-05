"""SearchResult: the common return type of BFS, Dijkstra and A*."""
from __future__ import annotations

from dataclasses import dataclass, field

INF = float("inf")


@dataclass
class SearchResult:
    """Outcome of one shortest-path search plus instrumentation counters."""

    found: bool = False
    path: list[int] = field(default_factory=list)
    cost: float = INF
    nodes_expanded: int = 0
    nodes_generated: int = 0
    max_frontier: int = 0
    expansion_order: list[int] = field(default_factory=list)
    elapsed_ms: float = 0.0
    algorithm: str = ""
    reason: str = ""
