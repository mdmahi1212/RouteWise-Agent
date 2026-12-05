"""Shared test helpers: random grid generation (shell zone, may use random)."""
from __future__ import annotations

import random

from routewise.core.grid import FLOOR, SHELF, Grid


def random_grid(rng: random.Random, rows: int, cols: int, density: float,
                weighted: bool) -> Grid:
    g = Grid(rows, cols)
    for i in range(g.n):
        if rng.random() < density:
            g.cell_type[i] = SHELF
        if weighted:
            g.cost[i] = rng.randint(1, 9)
    return g


def random_pair(rng: random.Random, g: Grid) -> tuple[int, int]:
    free = [i for i in range(g.n) if g.cell_type[i] == FLOOR]
    if len(free) < 2:
        g.cell_type[0] = FLOOR
        g.cell_type[g.n - 1] = FLOOR
        return 0, g.n - 1
    return rng.choice(free), rng.choice(free)
