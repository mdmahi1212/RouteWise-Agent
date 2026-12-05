"""Path helpers: reconstruction, cost, moves (from-scratch zone)."""
from __future__ import annotations

from .grid import Grid


def reconstruct(parent: list[int], dst: int) -> list[int]:
    """Walk parent[] back from dst, then reverse in place. O(L) for path length L."""
    path: list[int] = []
    cur = dst
    while cur != -1:
        path.append(cur)
        cur = parent[cur]
    # two-pointer in-place reversal
    i = 0
    j = len(path) - 1
    while i < j:
        path[i], path[j] = path[j], path[i]
        i += 1
        j -= 1
    return path


def path_cost(grid: Grid, path: list[int]) -> float:
    """Sum of symmetric edge costs along the path. O(L)."""
    total = 0.0
    i = 1
    while i < len(path):
        total += grid.edge_cost(path[i - 1], path[i])
        i += 1
    return total


def move_letter(grid: Grid, a: int, b: int) -> str:
    """Direction letter U/R/D/L for one step a -> b. O(1)."""
    d = b - a
    if d == -grid.cols:
        return "U"
    if d == grid.cols:
        return "D"
    if d == 1:
        return "R"
    if d == -1:
        return "L"
    return "?"


def path_to_moves(grid: Grid, path: list[int]) -> list[str]:
    """Moves like ['R','R','D']. O(L)."""
    out: list[str] = []
    i = 1
    while i < len(path):
        out.append(move_letter(grid, path[i - 1], path[i]))
        i += 1
    return out


ARROWS = (("U", "^"), ("R", ">"), ("D", "v"), ("L", "<"))


def path_to_arrows(grid: Grid, path: list[int]) -> list[str]:
    """Arrow characters for each step (for text output). O(L)."""
    out: list[str] = []
    for m in path_to_moves(grid, path):
        ch = "?"
        for letter, arrow in ARROWS:
            if letter == m:
                ch = arrow
        out.append(ch)
    return out


def is_valid_path(grid: Grid, path: list[int]) -> bool:
    """True if every cell is walkable and consecutive cells are adjacent. O(L)."""
    if not path:
        return False
    for cid in path:
        if not grid.is_walkable(cid):
            return False
    i = 1
    while i < len(path):
        if grid.manhattan(path[i - 1], path[i]) != 1:
            return False
        i += 1
    return True
