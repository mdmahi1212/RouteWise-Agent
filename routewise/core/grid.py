"""Grid model for the warehouse (from-scratch zone).

Cells are addressed by a flat id: cell_id(r, c) = r * cols + c.
All per-cell data lives in flat Python lists indexed by cell id.

Movement is 4-connected with a FIXED neighbour order: Up, Right, Down, Left.
Edge cost between adjacent walkable cells u, v is (cost[u] + cost[v]) / 2,
which makes the graph symmetric (d(a, b) == d(b, a)); 2-opt relies on that.
"""
from __future__ import annotations

FLOOR = 0
SHELF = 1
WALL = 2
BLOCKED = 3

TYPE_NAMES = ("FLOOR", "SHELF", "WALL", "BLOCKED")

PENDING = "PENDING"
PICKED = "PICKED"
UNREACHABLE = "UNREACHABLE"
SKIPPED = "SKIPPED"


class Grid:
    """A rows x cols warehouse grid with cell types and traversal costs.

    Space: O(V) where V = rows * cols.
    """

    __slots__ = ("rows", "cols", "n", "cell_type", "cost")

    def __init__(self, rows: int, cols: int,
                 cell_type: list[int] | None = None,
                 cost: list[int] | None = None) -> None:
        """Create a grid. O(V) time and space."""
        if rows < 1 or cols < 1:
            raise ValueError("grid must have at least 1 row and 1 column")
        self.rows = rows
        self.cols = cols
        self.n = rows * cols
        self.cell_type = cell_type if cell_type is not None else [FLOOR] * self.n
        self.cost = cost if cost is not None else [1] * self.n
        if len(self.cell_type) != self.n or len(self.cost) != self.n:
            raise ValueError("cell_type/cost length must equal rows*cols")

    def cell_id(self, r: int, c: int) -> int:
        """Flat id of (r, c). O(1)."""
        return r * self.cols + c

    def rc(self, cid: int) -> tuple[int, int]:
        """(row, col) of a flat id. O(1)."""
        return divmod(cid, self.cols)

    def in_bounds(self, r: int, c: int) -> bool:
        """True if (r, c) lies inside the grid. O(1)."""
        return 0 <= r < self.rows and 0 <= c < self.cols

    def is_walkable(self, cid: int) -> bool:
        """True if the cell is FLOOR. O(1)."""
        return self.cell_type[cid] == FLOOR

    def neighbors(self, cid: int) -> list[int]:
        """Walkable 4-neighbours in fixed order Up, Right, Down, Left. O(1)."""
        cols = self.cols
        r = cid // cols
        c = cid - r * cols
        ct = self.cell_type
        out: list[int] = []
        if r > 0 and ct[cid - cols] == FLOOR:
            out.append(cid - cols)
        if c < cols - 1 and ct[cid + 1] == FLOOR:
            out.append(cid + 1)
        if r < self.rows - 1 and ct[cid + cols] == FLOOR:
            out.append(cid + cols)
        if c > 0 and ct[cid - 1] == FLOOR:
            out.append(cid - 1)
        return out

    def edge_cost(self, u: int, v: int) -> float:
        """Symmetric edge cost (cost[u] + cost[v]) / 2. O(1)."""
        return (self.cost[u] + self.cost[v]) / 2.0

    def min_edge_cost(self) -> float:
        """Smallest possible edge cost = smallest walkable cell cost. O(V)."""
        best = 10
        ct = self.cell_type
        cost = self.cost
        i = 0
        while i < self.n:
            if ct[i] == FLOOR and cost[i] < best:
                best = cost[i]
            i += 1
        if best == 10:
            return 1.0
        return float(best)

    def manhattan(self, a: int, b: int) -> int:
        """Manhattan distance between two cells. O(1)."""
        ar, ac = divmod(a, self.cols)
        br, bc = divmod(b, self.cols)
        return abs(ar - br) + abs(ac - bc)

    def copy(self) -> "Grid":
        """Independent copy. O(V)."""
        return Grid(self.rows, self.cols, self.cell_type[:], self.cost[:])

    def count_walkable(self) -> int:
        """Number of FLOOR cells. O(V)."""
        k = 0
        for t in self.cell_type:
            if t == FLOOR:
                k += 1
        return k


class Product:
    """A product to pick: id, label, cell and status."""

    __slots__ = ("pid", "label", "cell", "status")

    def __init__(self, pid: int, label: str, cell: int, status: str = PENDING) -> None:
        self.pid = pid
        self.label = label
        self.cell = cell
        self.status = status

    def copy(self) -> "Product":
        """Copy. O(1)."""
        return Product(self.pid, self.label, self.cell, self.status)


class Event:
    """A scheduled world event: at tick t, block or unblock a cell."""

    __slots__ = ("t", "kind", "cell")

    def __init__(self, t: int, kind: str, cell: int) -> None:
        if kind != "block" and kind != "unblock":
            raise ValueError("event kind must be 'block' or 'unblock'")
        self.t = t
        self.kind = kind
        self.cell = cell


class Warehouse:
    """A complete layout: grid, start, station, products and events."""

    __slots__ = ("grid", "start", "station", "products", "events", "name")

    def __init__(self, grid: Grid, start: int, station: int,
                 products: list[Product] | None = None,
                 events: list[Event] | None = None, name: str = "") -> None:
        self.grid = grid
        self.start = start
        self.station = station
        self.products = products if products is not None else []
        self.events = events if events is not None else []
        self.name = name

    def copy(self) -> "Warehouse":
        """Deep copy (events are immutable and shared). O(V + k)."""
        return Warehouse(self.grid.copy(), self.start, self.station,
                         [p.copy() for p in self.products], self.events[:], self.name)
