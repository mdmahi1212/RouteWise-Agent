"""Core objects -> JSON-ready dicts (shell zone). Cells are flat ids; the client knows `cols`."""
from __future__ import annotations

from routewise.core.agent import Agent, LogEntry, SearchRecord
from routewise.core.grid import BLOCKED
from routewise.core.search_result import INF, SearchResult
from routewise.core.simulation import Simulation
from routewise.core.tour import TourPlan


def num(x: float):
    """JSON has no Infinity: map inf -> None and keep ints tidy."""
    if x == INF:
        return None
    return int(x) if float(x).is_integer() else round(x, 3)


def search_result(r: SearchResult, include_order: bool = True) -> dict:
    d = {
        "algorithm": r.algorithm, "found": r.found, "path": r.path, "cost": num(r.cost),
        "nodes_expanded": r.nodes_expanded, "nodes_generated": r.nodes_generated,
        "max_frontier": r.max_frontier, "elapsed_ms": round(r.elapsed_ms, 3), "reason": r.reason,
    }
    if include_order:
        d["expansion_order"] = r.expansion_order
    return d


def log_entry(e: LogEntry) -> dict:
    return {"tick": e.tick, "phase": e.phase, "rule": e.rule, "message": e.message,
            "cells": e.cells, "level": e.level}


def search_record(s: SearchRecord) -> dict:
    d = search_result(s.result)
    d["tick"] = s.tick
    d["kind"] = s.kind
    return d


def tour_plan(t: TourPlan, labels: list[str]) -> dict:
    return {"strategy": t.strategy, "order": t.order, "labels": [labels[i] for i in t.order],
            "cost": num(t.cost), "swaps": [[i, j, num(g)] for i, j, g in t.swaps], "sweeps": t.sweeps}


def sim_state(sim: Simulation, sim_id: str) -> dict:
    a: Agent = sim.agent
    wg = sim.world.grid
    picked = sum(1 for p in a.products if p.status == "PICKED")
    reachable = sum(1 for p in a.products if p.status != "UNREACHABLE")
    return {
        "sim_id": sim_id, "tick": sim.tick, "state": a.state, "pos": a.pos, "heading": a.heading,
        "distance": num(a.distance), "replans": a.replans, "nodes_expanded_total": a.nodes_expanded_total,
        "extra_distance": num(a.extra_distance), "picked": picked, "reachable": reachable,
        "total": len(a.products),
        "products": [{"label": p.label, "cell": p.cell, "status": p.status} for p in a.products],
        "target": a.target_name(), "path": a.remaining_path(), "path_kind": a.path_kind,
        "trajectory": a.trajectory,
        "tour_queue": [a.products[i].label for i in a.tour_queue],
        "world_blocked": [i for i in range(wg.n) if wg.cell_type[i] == BLOCKED],
        "known_blocked": [i for i in range(a.known.n) if a.known.cell_type[i] == BLOCKED],
        "banner": {"level": a.banner_level, "text": a.banner_text},
        "finished": sim.finished(), "sensor_radius": a.radius,
        "algorithm": sim.algorithm, "strategy": sim.strategy, "seed": sim.seed,
        "station": sim.world.station, "start": sim.layout.start,
    }


def plan_info(sim: Simulation) -> dict:
    a = sim.agent
    labels = a.tour_labels
    return {
        "pois": a.tour_pois, "labels": labels,
        "comparison": [tour_plan(t, labels) for t in a.comparison],
        "chosen": tour_plan(a.tour_plan, labels) if a.tour_plan else None,
    }
