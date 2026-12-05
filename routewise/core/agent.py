"""Rule-based Observe -> Decide -> Act agent (from-scratch zone).

The robot plans ONLY on its own known map. Each tick it senses the true world
within Manhattan radius r, updates the known map, then fires the first
matching rule:

  R1 at a pending product target            -> PICK it
  R2 nothing pending and at the station     -> DONE
  R8 (Extension) a cleared cell makes an UNREACHABLE product reachable again
                                            -> restore it, re-optimise the tour
  R3 a newly known obstacle lies on the remaining path
                                            -> REPLAN from the current cell
  R4 replanning found no path to a product  -> mark it UNREACHABLE, re-optimise
  R5 no path to the station either          -> FAILED
  R6 current leg finished                   -> take the next tour target, plan its path
  R7 otherwise                              -> MOVE one step
"""
from __future__ import annotations

from .dijkstra import dijkstra_all
from .distance_matrix import build_distance_matrix
from .grid import FLOOR, PENDING, PICKED, UNREACHABLE, Grid, Product, Warehouse
from .path_utils import move_letter, path_cost
from .search import run_search
from .search_result import INF, SearchResult
from .tour import HELD_KARP_MAX_K, TourPlan, plan_tour

IDLE = "IDLE"
PLANNING = "PLANNING"
MOVING = "MOVING"
PICKING = "PICKING"
REPLANNING = "REPLANNING"
RETURNING = "RETURNING"
DONE = "DONE"
FAILED = "FAILED"

STATION = -1   # target id meaning "the station"
NO_TARGET = -2

ALGO_NAMES = (("bfs", "BFS"), ("dijkstra", "Dijkstra"), ("astar", "A*"),
              ("weighted_astar", "Weighted A*"), ("dfs", "DFS"), ("bellman_ford", "Bellman-Ford"))
STRATEGY_NAMES = (("fixed", "fixed order"), ("nn", "nearest neighbour"),
                  ("2opt", "NN + 2-opt"), ("optimal", "Held-Karp optimal"))


def _lookup(pairs: tuple, key: str) -> str:
    for k, v in pairs:
        if k == key:
            return v
    return key


class LogEntry:
    """One line of the decision log. `cells` holds related cell ids."""

    __slots__ = ("tick", "phase", "rule", "message", "cells", "level")

    def __init__(self, tick: int, phase: str, rule: str, message: str,
                 cells: list[int] | None = None, level: str = "info") -> None:
        self.tick = tick
        self.phase = phase
        self.rule = rule
        self.message = message
        self.cells = cells if cells is not None else []
        self.level = level


class SearchRecord:
    """A search the agent ran (for the UI's explored-cells overlay)."""

    __slots__ = ("tick", "kind", "result")

    def __init__(self, tick: int, kind: str, result: SearchResult) -> None:
        self.tick = tick
        self.kind = kind
        self.result = result


class Agent:
    """The robot: known map, tour, current path and the rule engine."""

    def __init__(self, layout: Warehouse, algorithm: str = "astar",
                 strategy: str = "2opt", sensor_radius: int = 1) -> None:
        self.known: Grid = layout.grid.copy()
        self.pos = layout.start
        self.station = layout.station
        self.products: list[Product] = [p.copy() for p in layout.products]
        self.algorithm = algorithm
        self.strategy = strategy
        self.radius = sensor_radius if sensor_radius >= 1 else 1
        self.state = IDLE
        self.tour_queue: list[int] = []   # product indices still to visit, in order
        self.target = NO_TARGET
        self.path: list[int] = [self.pos]
        self.path_i = 0                   # path[path_i] == pos
        self.path_kind = "plan"           # "plan" (blue) or "replan" (orange)
        self.distance = 0.0
        self.replans = 0
        self.nodes_expanded_total = 0
        self.extra_distance = 0.0
        self.trajectory: list[int] = [self.pos]
        self.heading = "R"
        self.log: list[LogEntry] = []
        self.searches: list[SearchRecord] = []
        self.comparison: list[TourPlan] = []
        self.tour_plan: TourPlan | None = None
        self.tour_pois: list[int] = []
        self.tour_labels: list[str] = []
        self.banner_level = ""
        self.banner_text = ""
        self.finish_tick = -1

    # ---------- helpers ----------
    def rc_str(self, cid: int) -> str:
        r, c = self.known.rc(cid)
        return f"({r},{c})"

    def algo_name(self) -> str:
        return _lookup(ALGO_NAMES, self.algorithm)

    def _emit(self, tick: int, phase: str, rule: str, msg: str,
              cells: list[int] | None = None, level: str = "info") -> None:
        self.log.append(LogEntry(tick, phase, rule, msg, cells, level))

    def target_cell(self) -> int:
        if self.target == STATION:
            return self.station
        if self.target >= 0:
            return self.products[self.target].cell
        return self.pos

    def target_name(self) -> str:
        if self.target == STATION:
            return "the station"
        if self.target >= 0:
            return "product " + self.products[self.target].label
        return "nothing"

    def count_status(self, status: str) -> int:
        k = 0
        for p in self.products:
            if p.status == status:
                k += 1
        return k

    def remaining_path(self) -> list[int]:
        return self.path[self.path_i:]

    def is_finished(self) -> bool:
        return self.state == DONE or self.state == FAILED

    def _search(self, tick: int, dst: int, kind: str) -> SearchResult:
        res = run_search(self.known, self.pos, dst, self.algorithm)
        self.nodes_expanded_total += res.nodes_expanded
        self.searches.append(SearchRecord(tick, kind, res))
        return res

    def _fail(self, tick: int, rule: str, msg: str) -> None:
        self.state = FAILED
        self.finish_tick = tick
        self.banner_level = "error"
        self.banner_text = msg
        self._emit(tick, "DECIDE", rule, msg, [self.pos], "error")

    # ---------- planning ----------
    def _optimize(self, tick: int, rule: str, initial: bool = False) -> bool:
        """Recompute distances from the current cell and re-run the strategy.

        Marks products with no path as UNREACHABLE. Returns False if the
        station itself cannot be reached. O(m V log V + strategy cost).
        """
        pending: list[int] = []
        i = 0
        while i < len(self.products):
            if self.products[i].status == PENDING:
                pending.append(i)
            i += 1
        pois = [self.pos]
        for pi in pending:
            pois.append(self.products[pi].cell)
        pois.append(self.station)
        m = len(pois)
        dm = build_distance_matrix(self.known, pois)
        D = dm.D
        if D[0][m - 1] == INF:
            return False
        nodes: list[int] = []
        j = 1
        while j <= len(pending):
            p = self.products[pending[j - 1]]
            if D[0][j] == INF:
                p.status = UNREACHABLE
                self._emit(tick, "DECIDE", rule,
                           f"Product {p.label} at {self.rc_str(p.cell)} is unreachable — skipped",
                           [p.cell], "warn")
                self.banner_level = "warn"
                self.banner_text = f"Product {p.label} unreachable — skipped"
            else:
                nodes.append(j)
            j += 1
        plan = plan_tour(D, 0, nodes, m - 1, self.strategy)
        self.tour_plan = plan
        self.tour_pois = pois
        self.tour_labels = ["Robot"] + [self.products[pi].label for pi in pending] + ["Station"]
        self.tour_queue = []
        for node in plan.order[1:len(plan.order) - 1]:
            self.tour_queue.append(pending[node - 1])
        if initial:
            self.comparison = []
            for s in ("fixed", "nn", "2opt", "optimal"):
                if s == "optimal" and len(nodes) > HELD_KARP_MAX_K:
                    continue
                self.comparison.append(plan_tour(D, 0, nodes, m - 1, s))
        seq = "Robot"
        for pi in self.tour_queue:
            seq += "→" + self.products[pi].label
        seq += "→Station"
        msg = f"Tour planned with {_lookup(STRATEGY_NAMES, self.strategy)}: {seq} (cost {plan.cost:g})"
        if initial and self.comparison:
            msg += f"; fixed order would cost {self.comparison[0].cost:g}"
        if plan.swaps:
            msg += f"; 2-opt made {len(plan.swaps)} improvement(s)"
        self._emit(tick, "DECIDE", rule, msg)
        return True

    def _next_leg(self, tick: int, rule: str) -> bool:
        """Pop the next target and plan its path. Returns False if it failed."""
        if self.tour_queue:
            self.target = self.tour_queue.pop(0)
        else:
            self.target = STATION
        dst = self.target_cell()
        res = self._search(tick, dst, "plan")
        if not res.found:
            return self._handle_no_path(tick)
        self.path = res.path
        self.path_i = 0
        self.path_kind = "plan"
        self._emit(tick, "DECIDE", rule,
                   f"Next target: {self.target_name()} at {self.rc_str(dst)} — "
                   f"{self.algo_name()} path of {len(res.path) - 1} steps, cost {res.cost:g} "
                   f"({res.nodes_expanded} nodes expanded)", res.path)
        return True

    def _handle_no_path(self, tick: int) -> bool:
        """R4 / R5: the current target cannot be reached on the known map."""
        if self.target >= 0:
            p = self.products[self.target]
            p.status = UNREACHABLE
            self.banner_level = "warn"
            self.banner_text = f"Product {p.label} unreachable — skipped"
            self._emit(tick, "DECIDE", "R4",
                       f"No path to product {p.label} → marked UNREACHABLE; "
                       f"re-optimizing the remaining tour from {self.rc_str(self.pos)}",
                       [p.cell], "warn")
            if not self._optimize(tick, "R4"):
                self._fail(tick, "R5", "Robot trapped — no path to station")
                return False
            return self._next_leg(tick, "R4")
        self._fail(tick, "R5", "Robot trapped — no path to station")
        return False

    def start(self, tick: int = 0) -> None:
        """Initial planning. Raises ValueError if the station is unreachable."""
        self.state = PLANNING
        self._emit(tick, "DECIDE", "PLAN",
                   f"Planning: {len(self.products)} product(s), algorithm {self.algo_name()}, "
                   f"strategy {_lookup(STRATEGY_NAMES, self.strategy)}, sensor radius {self.radius}")
        if not self._optimize(tick, "PLAN", initial=True):
            raise ValueError("station is unreachable from the robot's start cell")
        if not self.products:
            self._emit(tick, "DECIDE", "PLAN", "Nothing to pick — empty order")
        self._next_leg(tick, "PLAN")
        if not self.is_finished():
            self.state = MOVING

    # ---------- the agent loop ----------
    def observe(self, world: Grid, tick: int) -> tuple[list[int], list[int]]:
        """OBSERVE: copy true cell types within radius into the known map. O(r^2)."""
        new_obs: list[int] = []
        cleared: list[int] = []
        r0, c0 = self.known.rc(self.pos)
        rad = self.radius
        dr = -rad
        while dr <= rad:
            span = rad - abs(dr)
            dc = -span
            while dc <= span:
                r = r0 + dr
                c = c0 + dc
                if self.known.in_bounds(r, c):
                    cid = r * self.known.cols + c
                    wt = world.cell_type[cid]
                    if wt != self.known.cell_type[cid]:
                        self.known.cell_type[cid] = wt
                        if wt == FLOOR:
                            cleared.append(cid)
                        else:
                            new_obs.append(cid)
                dc += 1
            dr += 1
        if new_obs:
            s = ""
            for cid in new_obs:
                s += (", " if s else "") + self.rc_str(cid)
            self._emit(tick, "OBSERVE", "SENSE", f"Sensor detected new obstacle(s) at {s}", new_obs, "warn")
        if cleared:
            s = ""
            for cid in cleared:
                s += (", " if s else "") + self.rc_str(cid)
            self._emit(tick, "OBSERVE", "SENSE", f"Sensor saw cleared cell(s) at {s}", cleared)
        return new_obs, cleared

    def tick(self, world: Grid, tick: int) -> None:
        """One Observe -> Decide -> Act cycle."""
        if self.is_finished():
            return
        _new_obs, cleared = self.observe(world, tick)

        # R1: at a pending product -> pick it
        if self.target >= 0:
            p = self.products[self.target]
            if self.pos == p.cell and p.status == PENDING:
                p.status = PICKED
                self.state = PICKING
                total = len(self.products) - self.count_status(UNREACHABLE)
                self._emit(tick, "DECIDE", "R1",
                           f"Picked product {p.label} at {self.rc_str(p.cell)} "
                           f"({self.count_status(PICKED)}/{total} picked)", [p.cell])
                return

        # R2: nothing pending and at the station -> done
        if self.count_status(PENDING) == 0 and self.pos == self.station:
            self.state = DONE
            self.finish_tick = tick
            picked = self.count_status(PICKED)
            unreach = self.count_status(UNREACHABLE)
            if not self.products:
                msg = "Nothing to pick — robot is at the station"
            elif unreach == 0:
                msg = (f"All items picked — returned to station in {tick} ticks "
                       f"(cost {self.distance:g})")
            else:
                msg = (f"Done: {picked}/{len(self.products)} picked, {unreach} unreachable — "
                       f"returned to station in {tick} ticks (cost {self.distance:g})")
            self.banner_level = "success" if unreach == 0 else "warn"
            self.banner_text = msg
            self._emit(tick, "DECIDE", "R2", msg, [self.pos], "success")
            return

        # R8 (Extension): a cleared cell may make an unreachable product reachable
        if cleared and self.count_status(UNREACHABLE) > 0:
            dist, _par = dijkstra_all(self.known, self.pos)
            restored = ""
            for p in self.products:
                if p.status == UNREACHABLE and dist[p.cell] != INF:
                    p.status = PENDING
                    restored += (", " if restored else "") + p.label
            if restored:
                self._emit(tick, "DECIDE", "R8",
                           f"Path reopened — product(s) {restored} reachable again; re-optimizing tour")
                if not self._optimize(tick, "R8"):
                    self._fail(tick, "R5", "Robot trapped — no path to station")
                    return
                self._next_leg(tick, "R8")
                self.state = REPLANNING
                return

        # R3: newly known obstacle on the remaining path -> replan from here
        rem = self.remaining_path()
        blocked_at = -1
        for cid in rem:
            if self.known.cell_type[cid] != FLOOR:
                blocked_at = cid
                break
        if blocked_at != -1:
            old_cost = path_cost(self.known, rem)
            self.replans += 1
            res = self._search(tick, self.target_cell(), "replan")
            if res.found:
                self.path = res.path
                self.path_i = 0
                self.path_kind = "replan"
                detour = res.cost - old_cost
                if detour > 0:
                    self.extra_distance += detour
                self.state = REPLANNING
                self._emit(tick, "DECIDE", "R3",
                           f"Obstacle detected at {self.rc_str(blocked_at)} on planned path → "
                           f"replanning with {self.algo_name()} from {self.rc_str(self.pos)}: "
                           f"new route cost {res.cost:g} ({detour:+g} vs old route)",
                           res.path, "warn")
                return
            self._emit(tick, "DECIDE", "R3",
                       f"Obstacle detected at {self.rc_str(blocked_at)} on planned path → "
                       f"replanning with {self.algo_name()} found NO path to {self.target_name()}",
                       [blocked_at], "warn")
            self._handle_no_path(tick)
            if not self.is_finished():
                self.state = REPLANNING
            return

        # R6: leg finished -> next target
        if self.path_i >= len(self.path) - 1:
            if not self._next_leg(tick, "R6"):
                return
            if len(self.path) <= 1:
                return  # next target is right here; R1/R2 fire next tick

        # R7: move one step
        self._act_move(world, tick)

    def _act_move(self, world: Grid, tick: int) -> None:
        """ACT: move one cell along the path, accumulating the edge cost."""
        if self.path_i >= len(self.path) - 1:
            return
        nxt = self.path[self.path_i + 1]
        if world.cell_type[nxt] != FLOOR:
            # cannot happen with radius >= 1 (the next cell is always sensed first)
            self._emit(tick, "ACT", "R7", f"Move to {self.rc_str(nxt)} refused: cell not walkable",
                       [nxt], "error")
            return
        self.heading = move_letter(self.known, self.pos, nxt)
        self.distance += world.edge_cost(self.pos, nxt)
        self.pos = nxt
        self.path_i += 1
        self.trajectory.append(nxt)
        self.state = RETURNING if self.target == STATION else MOVING
        left = len(self.path) - 1 - self.path_i
        self._emit(tick, "ACT", "R7",
                   f"Moved {self.heading} to {self.rc_str(nxt)} toward {self.target_name()} "
                   f"({left} step{'s' if left != 1 else ''} left)", [nxt])
