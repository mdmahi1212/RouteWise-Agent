import pytest

from routewise.core.agent import DONE, FAILED
from routewise.core.grid import FLOOR, PENDING, PICKED, UNREACHABLE
from routewise.core.simulation import Simulation
from routewise.io.presets import PRESETS, load_preset


def run(key, algo="astar", strategy="2opt", radius=1, seed=0):
    sim = Simulation(load_preset(key), algo, strategy, radius, seed)
    trail = [sim.agent.pos]
    while not sim.finished():
        sim.step(1)
        trail.append(sim.agent.pos)
        # never inside a non-walkable cell
        assert sim.world.grid.cell_type[sim.agent.pos] == FLOOR
    assert sim.invariant_violations == 0
    for a, b in zip(trail, trail[1:]):
        assert sim.world.grid.manhattan(a, b) <= 1
    return sim


def test_preset1_normal():
    sim = run("normal_pick_run")
    a = sim.agent
    assert a.state == DONE and a.pos == sim.world.station
    assert all(p.status == PICKED for p in a.products)
    costs = {t.strategy: t.cost for t in a.comparison}
    assert costs["2opt"] < costs["fixed"]


def test_preset2_blocked_aisle():
    sim = run("blocked_aisle")
    a = sim.agent
    assert a.state == DONE and a.replans >= 1
    assert any(e.rule == "R3" for e in a.log)
    assert a.extra_distance > 0


def test_preset3_unreachable():
    sim = Simulation(load_preset("unreachable_product"))
    c = [p for p in sim.agent.products if p.label == "C"][0]
    assert c.status == UNREACHABLE  # flagged before the run
    sim.run_to_end()
    assert sim.agent.state == DONE
    assert all(p.status == PICKED for p in sim.agent.products if p.label != "C")


def test_preset4_weighted_all_algorithms():
    costs = {}
    for algo in ("bfs", "dijkstra", "astar"):
        sim = run("weighted_zones", algo)
        assert sim.agent.state == DONE
        costs[algo] = sim.agent.distance
    assert costs["bfs"] > costs["dijkstra"] == costs["astar"]


def test_preset5_trapped():
    sim = run("trapped_mid_route")
    assert sim.agent.state == FAILED
    assert "trapped" in sim.agent.banner_text


def test_preset6_big():
    sim = run("big_warehouse")
    assert sim.agent.state == DONE and len(sim.agent.products) == 12


def test_preset7_empty():
    sim = run("empty_order")
    assert sim.agent.state == DONE and sim.tick <= 1
    assert "Nothing to pick" in sim.agent.banner_text


def test_preset8_product_at_station():
    sim = Simulation(load_preset("product_at_station"))
    sim.step(1)
    a = [p for p in sim.agent.products if p.label == "A"][0]
    assert a.status == PICKED and sim.agent.distance == 0
    sim.run_to_end()
    assert sim.agent.state == DONE


@pytest.mark.parametrize("key", [k for k, _ in PRESETS])
def test_all_presets_all_algorithms_terminate(key):
    for algo in ("bfs", "dijkstra", "astar", "weighted_astar", "dfs", "bellman_ford"):
        for strategy in ("fixed", "nn", "2opt", "optimal"):
            sim = run(key, algo, strategy)
            assert sim.agent.state in (DONE, FAILED)
            assert not any(p.status == PENDING for p in sim.agent.products) or sim.agent.state == FAILED


def test_determinism():
    def trace(seed):
        sim = Simulation(load_preset("normal_pick_run"), seed=seed)
        sim.step(15)
        sim.chaos()
        sim.run_to_end()
        return sim.agent.trajectory, [(e.tick, e.rule, e.message) for e in sim.agent.log]
    assert trace(5) == trace(5)


def test_live_obstacle_triggers_replan():
    sim = Simulation(load_preset("normal_pick_run"))
    cell = -1
    while cell == -1 and not sim.finished():
        sim.step(1)
        cell = sim.chaos()
    assert cell != -1
    sim.run_to_end()
    assert sim.agent.state == DONE and sim.agent.replans >= 1


def test_obstacle_rules():
    sim = Simulation(load_preset("normal_pick_run"))
    ok, _ = sim.apply_obstacle(sim.agent.pos, "block")
    assert not ok
    ok, _ = sim.apply_obstacle(sim.world.station, "block")
    assert not ok


def test_unblock_restores_product_r8():
    from routewise.io.layout_io import parse_text
    w = parse_text("S....A\n@block 1 0 3\n@unblock 4 0 3\n")
    sim = Simulation(w, sensor_radius=1)
    sim.run_to_end()
    rules = [e.rule for e in sim.agent.log]
    assert "R4" in rules and "R8" in rules
    assert sim.agent.state == DONE and sim.agent.products[0].status == PICKED


def test_invalid_layout_rejected():
    w = load_preset("normal_pick_run")
    w.products[0].cell = 22  # (1,2) is a shelf
    with pytest.raises(ValueError):
        Simulation(w)
