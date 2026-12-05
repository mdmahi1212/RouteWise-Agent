"""Simulation: the true world, the event schedule and the tick driver (from-scratch zone).

The world grid is the ground truth (it changes through scheduled events,
live user clicks and the Chaos button). The agent only knows what it has
sensed. No global state: everything lives in a Simulation instance.
"""
from __future__ import annotations

from .agent import FAILED, Agent, LogEntry
from .grid import BLOCKED, FLOOR, Event, Warehouse
from .merge_sort import merge_sort


class Lcg:
    """Tiny deterministic linear congruential RNG (same seed -> same numbers)."""

    __slots__ = ("state",)

    def __init__(self, seed: int) -> None:
        self.state = (seed * 2654435761 + 12345) & 0xFFFFFFFF

    def next_int(self, n: int) -> int:
        """Uniform-ish integer in [0, n). O(1)."""
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return (self.state >> 8) % n


def validate_layout(layout: Warehouse) -> list[str]:
    """Return a list of human-readable errors (empty = valid). O(V + k)."""
    g = layout.grid
    errors: list[str] = []
    if not (0 <= layout.start < g.n) or not g.is_walkable(layout.start):
        errors.append("start must be on a floor cell")
    if not (0 <= layout.station < g.n) or not g.is_walkable(layout.station):
        errors.append("station must be on a floor cell")
    for p in layout.products:
        if not (0 <= p.cell < g.n):
            errors.append(f"product {p.label} is outside the grid")
        elif not g.is_walkable(p.cell):
            errors.append(f"product {p.label} is on a shelf/wall/blocked cell")
    return errors


class Simulation:
    """World state + agent + scheduled events. step() advances one tick."""

    def __init__(self, layout: Warehouse, algorithm: str = "astar", strategy: str = "2opt",
                 sensor_radius: int = 1, seed: int = 0, max_ticks: int = 0) -> None:
        errors = validate_layout(layout)
        if errors:
            raise ValueError("; ".join(errors))
        self.layout = layout.copy()        # pristine copy for reset
        self.world = layout.copy()         # ground truth
        self.algorithm = algorithm
        self.strategy = strategy
        self.sensor_radius = sensor_radius
        self.seed = seed
        self.rng = Lcg(seed)
        self.tick = 0
        self.max_ticks = max_ticks if max_ticks > 0 else 20 * layout.grid.n + 200
        self.events: list[Event] = merge_sort(layout.events, lambda e: e.t)
        self.event_i = 0
        self.invariant_violations = 0
        self.agent = Agent(self.world, algorithm, strategy, sensor_radius)
        self._apply_events_upto(0)
        self.agent.start(0)

    # ----- world changes -----
    def _protected(self, cell: int) -> bool:
        return cell == self.agent.pos or cell == self.world.station

    def _set_cell(self, cell: int, action: str, source: str) -> tuple[bool, str]:
        g = self.world.grid
        r, c = g.rc(cell)
        where = f"({r},{c})"
        if action == "block":
            if self._protected(cell):
                return False, f"{source}: cannot block {where} (robot or station cell)"
            if g.cell_type[cell] != FLOOR:
                return False, f"{source}: {where} is not a floor cell"
            g.cell_type[cell] = BLOCKED
            return True, f"{source}: aisle cell {where} is now BLOCKED in the world"
        if action == "unblock":
            if g.cell_type[cell] != BLOCKED:
                return False, f"{source}: {where} is not blocked"
            g.cell_type[cell] = FLOOR
            return True, f"{source}: cell {where} is clear again"
        return False, f"unknown action '{action}'"

    def _world_log(self, msg: str, cell: int, ok: bool) -> None:
        self.agent.log.append(LogEntry(self.tick, "WORLD", "EVENT", msg, [cell],
                                       "info" if ok else "muted"))

    def _apply_events_upto(self, t: int) -> None:
        while self.event_i < len(self.events) and self.events[self.event_i].t <= t:
            e = self.events[self.event_i]
            ok, msg = self._set_cell(e.cell, e.kind, f"Scheduled event (t={e.t})")
            self._world_log(msg, e.cell, ok)
            self.event_i += 1

    def apply_obstacle(self, cell: int, action: str = "block") -> tuple[bool, str]:
        """Live user click: change the WORLD only; the robot must sense it."""
        if not (0 <= cell < self.world.grid.n):
            return False, "cell outside grid"
        ok, msg = self._set_cell(cell, action, "User")
        self._world_log(msg, cell, ok)
        return ok, msg

    def chaos(self) -> int:
        """Extension: block a random cell >= 3 steps ahead on the robot's path.

        Returns the blocked cell id, or -1 if no candidate exists.
        """
        a = self.agent
        rem = a.remaining_path()
        cands: list[int] = []
        product_cells = [p.cell for p in a.products]
        i = 3
        while i < len(rem):
            cid = rem[i]
            if cid != self.world.station and cid not in product_cells \
                    and self.world.grid.cell_type[cid] == FLOOR:
                cands.append(cid)
            i += 1
        if not cands:
            return -1
        cell = cands[self.rng.next_int(len(cands))]
        ok, msg = self._set_cell(cell, "block", "Chaos")
        self._world_log(msg, cell, ok)
        return cell if ok else -1

    # ----- stepping -----
    def finished(self) -> bool:
        return self.agent.is_finished()

    def step(self, n: int = 1) -> int:
        """Advance up to n ticks. Returns the number of ticks actually run."""
        ran = 0
        while ran < n and not self.finished():
            self.tick += 1
            self._apply_events_upto(self.tick)
            before = self.agent.pos
            self.agent.tick(self.world.grid, self.tick)
            after = self.agent.pos
            # invariants: at most one cell per tick, never inside a non-walkable cell
            if self.world.grid.manhattan(before, after) > 1 or \
                    self.world.grid.cell_type[after] != FLOOR:
                self.invariant_violations += 1
            if self.tick >= self.max_ticks and not self.finished():
                self.agent._fail(self.tick, "R5", "Stopped: tick limit reached")
            ran += 1
        return ran

    def run_to_end(self) -> int:
        """Run until DONE/FAILED. Returns the final tick."""
        while not self.finished():
            self.step(1)
        return self.tick

    def failed(self) -> bool:
        return self.agent.state == FAILED
