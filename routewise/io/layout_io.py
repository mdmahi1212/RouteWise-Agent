"""Layout I/O (shell zone): text grid <-> Warehouse, JSON dict <-> Warehouse,
plus a seeded aisle-style random warehouse generator.

Text format (one row per line, tokens separated by spaces OR packed):
  S start   H station (home)   P or A-Z (except S/H/X) product
  # shelf   X wall   % blocked   . floor (cost 1)   1-9 floor with that cost
Directive lines:  @start r c   @station r c   @block t r c   @unblock t r c
Comment lines start with '//' or '#' followed by lowercase text.
"""
from __future__ import annotations

import random
import re

from routewise.core.grid import BLOCKED, FLOOR, SHELF, WALL, Event, Grid, Product, Warehouse
from routewise.core.merge_sort import merge_sort

MAX_SIDE = 200
MAX_PRODUCTS = 30
RESERVED = "SHX"


class LayoutError(ValueError):
    """Raised for malformed layouts (message is shown to the user)."""


def _is_comment(line: str) -> bool:
    s = line.strip()
    return s.startswith("//") or (s.startswith("#") and re.search(r"[a-z]", s) is not None)


def parse_text(text: str, name: str = "") -> Warehouse:
    """Parse the text grid format. O(V)."""
    rows_tok: list[list[str]] = []
    directives: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or _is_comment(line):
            continue
        if line.strip().startswith("@"):
            directives.append(line.strip()[1:].split())
            continue
        toks = line.split()
        if len(toks) == 1 and len(toks[0]) > 1:
            toks = list(toks[0])
        rows_tok.append(toks)
    if not rows_tok:
        raise LayoutError("layout has no grid rows")
    rows, cols = len(rows_tok), len(rows_tok[0])
    for i, r in enumerate(rows_tok):
        if len(r) != cols:
            raise LayoutError(f"row {i} has {len(r)} cells, expected {cols}")
    if rows > MAX_SIDE or cols > MAX_SIDE:
        raise LayoutError(f"grid larger than {MAX_SIDE}x{MAX_SIDE}")
    g = Grid(rows, cols)
    start = station = -1
    prods: list[tuple[str, int]] = []
    auto = 0
    for r in range(rows):
        for c in range(cols):
            t = rows_tok[r][c]
            cid = r * cols + c
            if t == ".":
                pass
            elif t == "#":
                g.cell_type[cid] = SHELF
            elif t == "X":
                g.cell_type[cid] = WALL
            elif t == "%":
                g.cell_type[cid] = BLOCKED
            elif t == "S":
                start = cid
            elif t == "H":
                station = cid
            elif t.isdigit() and t != "0":
                g.cost[cid] = int(t)
            elif t == "P":
                prods.append(("", cid))
            elif re.fullmatch(r"[A-Z][0-9]{0,2}", t):
                prods.append((t, cid))
            else:
                raise LayoutError(f"unknown token '{t}' at ({r},{c})")
    events: list[Event] = []
    for d in directives:
        try:
            if d[0] == "start":
                start = int(d[1]) * cols + int(d[2])
            elif d[0] == "station":
                station = int(d[1]) * cols + int(d[2])
            elif d[0] in ("block", "unblock"):
                events.append(Event(int(d[1]), d[0], int(d[2]) * cols + int(d[3])))
            else:
                raise LayoutError(f"unknown directive '@{d[0]}'")
        except (IndexError, ValueError) as exc:
            raise LayoutError(f"bad directive '@{' '.join(d)}'") from exc
    if start == -1:
        raise LayoutError("layout has no start cell 'S'")
    if station == -1:
        station = start
    used = {lab for lab, _ in prods if lab}
    labelled: list[tuple[str, int]] = []
    for lab, cid in prods:
        if not lab:
            while chr(65 + auto) in used or chr(65 + auto) in RESERVED:
                auto += 1
            lab = chr(65 + auto)
            used.add(lab)
        labelled.append((lab, cid))
    labelled = merge_sort(labelled, key_fn=lambda x: x[0])  # listing order = label order
    products = [Product(i, lab, cid) for i, (lab, cid) in enumerate(labelled)]
    if len(products) > MAX_PRODUCTS:
        raise LayoutError(f"more than {MAX_PRODUCTS} products")
    return Warehouse(g, start, station, products, events, name)


def to_text(w: Warehouse) -> str:
    """Serialize to the text grid format. O(V)."""
    g = w.grid
    cells = []
    for cid in range(g.n):
        t = g.cell_type[cid]
        ch = {SHELF: "#", WALL: "X", BLOCKED: "%"}.get(t)
        if ch is None:
            ch = "." if g.cost[cid] == 1 else str(g.cost[cid])
        cells.append(ch)
    extra = []
    prod_cells = {p.cell for p in w.products}
    for p in w.products:
        cells[p.cell] = p.label
    if w.start in prod_cells:
        extra.append(f"@start {w.start // g.cols} {w.start % g.cols}")
    else:
        cells[w.start] = "S"
    if w.station != w.start:
        if w.station in prod_cells:
            extra.append(f"@station {w.station // g.cols} {w.station % g.cols}")
        else:
            cells[w.station] = "H"
    lines = ["// RouteWise layout v1"]
    for r in range(g.rows):
        lines.append(" ".join(cells[r * g.cols:(r + 1) * g.cols]))
    lines.extend(extra)
    for e in w.events:
        lines.append(f"@{e.kind} {e.t} {e.cell // g.cols} {e.cell % g.cols}")
    return "\n".join(lines) + "\n"


def _pos(v, rows: int, cols: int, what: str) -> int:
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise LayoutError(f"{what} must be [row, col]")
    r, c = int(v[0]), int(v[1])
    if not (0 <= r < rows and 0 <= c < cols):
        raise LayoutError(f"{what} ({r},{c}) is outside the grid")
    return r * cols + c


def from_json(d: dict) -> Warehouse:
    """Build a Warehouse from the JSON layout dict. O(V)."""
    if not isinstance(d, dict):
        raise LayoutError("layout must be a JSON object")
    try:
        rows, cols = int(d["rows"]), int(d["cols"])
    except (KeyError, TypeError, ValueError) as exc:
        raise LayoutError("layout needs integer 'rows' and 'cols'") from exc
    if not (1 <= rows <= MAX_SIDE and 1 <= cols <= MAX_SIDE):
        raise LayoutError(f"grid size must be between 1x1 and {MAX_SIDE}x{MAX_SIDE}")
    cells = d.get("cells")
    costs = d.get("costs")
    g = Grid(rows, cols)
    try:
        if cells is not None:
            for r in range(rows):
                for c in range(cols):
                    t = int(cells[r][c])
                    if t not in (FLOOR, SHELF, WALL, BLOCKED):
                        raise LayoutError(f"bad cell type {t} at ({r},{c})")
                    g.cell_type[r * cols + c] = t
        if costs is not None:
            for r in range(rows):
                for c in range(cols):
                    v = int(costs[r][c])
                    if not 1 <= v <= 9:
                        raise LayoutError(f"cost at ({r},{c}) must be 1-9")
                    g.cost[r * cols + c] = v
    except (IndexError, TypeError, ValueError) as exc:
        if isinstance(exc, LayoutError):
            raise
        raise LayoutError("'cells'/'costs' must be rows x cols integer arrays") from exc
    start = _pos(d.get("start"), rows, cols, "start")
    station = _pos(d.get("station", d.get("start")), rows, cols, "station")
    plist = d.get("products") or []
    if len(plist) > MAX_PRODUCTS:
        raise LayoutError(f"more than {MAX_PRODUCTS} products")
    products = []
    for i, p in enumerate(plist):
        label = str(p.get("label") or chr(65 + i % 26))
        products.append(Product(i, label, _pos(p.get("pos"), rows, cols, f"product {label}")))
    events = []
    for e in d.get("events") or []:
        kind = e.get("type")
        if kind not in ("block", "unblock"):
            raise LayoutError("event type must be 'block' or 'unblock'")
        events.append(Event(int(e.get("t", 0)), kind, _pos(e.get("pos"), rows, cols, "event pos")))
    return Warehouse(g, start, station, products, events, str(d.get("name", "")))


def to_json(w: Warehouse) -> dict:
    """Serialize a Warehouse to the JSON layout dict. O(V)."""
    g = w.grid
    rc = lambda cid: [cid // g.cols, cid % g.cols]  # noqa: E731
    return {
        "version": 1,
        "name": w.name,
        "rows": g.rows,
        "cols": g.cols,
        "cells": [g.cell_type[r * g.cols:(r + 1) * g.cols] for r in range(g.rows)],
        "costs": [g.cost[r * g.cols:(r + 1) * g.cols] for r in range(g.rows)],
        "start": rc(w.start),
        "station": rc(w.station),
        "products": [{"label": p.label, "pos": rc(p.cell)} for p in w.products],
        "events": [{"t": e.t, "type": e.kind, "pos": rc(e.cell)} for e in w.events],
    }


def parse_any(payload) -> Warehouse:
    """Accept a JSON dict, a JSON string or a text grid string."""
    if isinstance(payload, dict):
        return from_json(payload)
    if isinstance(payload, str):
        s = payload.strip()
        if s.startswith("{"):
            import json
            try:
                return from_json(json.loads(s))
            except json.JSONDecodeError as exc:
                raise LayoutError(f"invalid JSON: {exc.msg}") from exc
        return parse_text(s)
    raise LayoutError("layout must be a JSON object or a text grid")


def generate_warehouse(rows: int = 30, cols: int = 30, seed: int = 0, shelf_density: float = 0.85,
                       n_products: int = 8, cost_zones: bool = False, name: str = "") -> Warehouse:
    """Aisle-style random warehouse: double shelf columns, cross aisles every few rows.

    Products sit on floor cells next to shelves (pick faces). Deterministic per seed.
    """
    rng = random.Random(seed)
    rows = max(5, min(MAX_SIDE, rows))
    cols = max(5, min(MAX_SIDE, cols))
    g = Grid(rows, cols)
    block_h = 4 if rows < 40 else 6
    for r in range(1, rows - 1):
        if r % (block_h + 1) == 0:
            continue  # cross aisle
        seg = r // (block_h + 1)
        for c in range(1, cols - 1):
            if c % 3 == 0:
                continue  # vertical aisle
            pair = c // 3
            keep = random.Random(seed * 1_000_003 + seg * 997 + pair).random() < shelf_density
            if keep:
                g.cell_type[r * cols + c] = SHELF
    if cost_zones:
        for _ in range(max(1, (rows * cols) // 300)):
            r0, c0 = rng.randrange(rows), rng.randrange(cols)
            v = rng.randint(5, 9)
            for r in range(r0, min(rows, r0 + 4)):
                for c in range(c0, min(cols, c0 + 4)):
                    g.cost[r * cols + c] = v
    start = (rows - 1) * cols
    faces = []
    for cid in range(g.n):
        if g.cell_type[cid] != FLOOR or cid == start:
            continue
        if any(g.cell_type[n] == SHELF for n in _adj(g, cid)):
            faces.append(cid)
    rng.shuffle(faces)
    n_products = min(n_products, MAX_PRODUCTS, len(faces))
    labels = [ch for ch in "ABCDEFGIJKLMNOPQRTUVWYZ"] + [f"P{i}" for i in range(30)]
    products = [Product(i, labels[i], faces[i]) for i in range(n_products)]
    return Warehouse(g, start, start, products, [], name or f"Random {rows}x{cols} seed {seed}")


def _adj(g: Grid, cid: int) -> list[int]:
    r, c = divmod(cid, g.cols)
    out = []
    for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1)):
        if g.in_bounds(r + dr, c + dc):
            out.append((r + dr) * g.cols + c + dc)
    return out
