"""Built-in demo scenarios (shell zone). Each is also exported to layouts/."""
from __future__ import annotations

from routewise.core.grid import Warehouse

from .layout_io import generate_warehouse, parse_text

NORMAL = """
// Preset 1: Normal Pick Run (15x20, 6 products, unit cost)
....................
..##..##..##..##....
..##..##..##..##A...
..##..##..##C.##....
..##..##..##..##....
..##..##E.##..##....
..##..##..##..##....
....................
..##..##..##..##....
..##..##..##..##....
..##D.##..##..##....
..##..##..##.F##....
.B##..##..##..##....
..##..##..##..##....
S...................
"""

BLOCKED_AISLE = """
// Preset 2: Blocked Aisle (block appears on the planned aisle at t=10)
...............
.####.####.###.
S..B..........A
.####.####.####
...............
@block 10 2 12
"""

UNREACHABLE = """
// Preset 3: Unreachable Product (C is fully enclosed by shelves)
S...........
..##..##..##
..##..##..##
.A##..##.B##
............
..###...##..
..#C#...##D.
..###...##..
............
"""

WEIGHTED = """
// Preset 4: Weighted Zones (congested aisles cost 5-9)
S..999999999.A.
.#############.
...............
.##5##.##5##.##
.##5##.##5##.##
.C.55555555...B
...............
"""

TRAPPED = """
// Preset 5: Trapped Mid-Route (events seal the robot's corridor)
XXXXXXXXXXXX
S..........A
XXXXXXXXXXXX
XXXXXXXXXXXX
XXXXXXXXXXXX
@block 4 1 7
@block 4 1 2
"""

EMPTY = """
// Preset 7: Empty Order (no products)
..........
.##..##...
.##..##...
..........
.##..##...
.##..##...
..........
S.........
"""

AT_STATION = """
// Preset 8: Product at Station (product A sits on the start/station cell)
..........
.##..##...
.##B.##...
..........
.##..##C..
.##..##...
#.........
A.........
@start 7 0
"""

PRESETS = (
    ("normal_pick_run", "1 · Normal Pick Run"),
    ("blocked_aisle", "2 · Blocked Aisle"),
    ("unreachable_product", "3 · Unreachable Product (edge)"),
    ("weighted_zones", "4 · Weighted Zones"),
    ("trapped_mid_route", "5 · Trapped Mid-Route (edge)"),
    ("big_warehouse", "6 · Big Warehouse 60×60"),
    ("empty_order", "7 · Empty Order (edge)"),
    ("product_at_station", "8 · Product at Station (edge)"),
)


def preset_names() -> list[tuple[str, str]]:
    return list(PRESETS)


def load_preset(key: str) -> Warehouse:
    """Return a fresh Warehouse for a preset key. Raises KeyError if unknown."""
    title = dict(PRESETS).get(key)
    if title is None:
        raise KeyError(key)
    if key == "big_warehouse":
        w = generate_warehouse(60, 60, seed=7, shelf_density=0.9, n_products=12, cost_zones=False)
    else:
        text = {
            "normal_pick_run": NORMAL, "blocked_aisle": BLOCKED_AISLE,
            "unreachable_product": UNREACHABLE, "weighted_zones": WEIGHTED,
            "trapped_mid_route": TRAPPED, "empty_order": EMPTY,
            "product_at_station": AT_STATION,
        }[key]
        w = parse_text(text)
    w.name = title
    return w

