import random

import pytest

from routewise.core.astar import astar
from routewise.core.bfs import bfs
from routewise.core.dijkstra import dijkstra, dijkstra_all, dijkstra_indexed
from routewise.core.grid import SHELF, Grid
from routewise.core.path_utils import is_valid_path, path_cost, path_to_moves, reconstruct
from tests.helpers import random_grid, random_pair

ALGOS = [bfs, dijkstra, astar]


def grid_from(rows):
    g = Grid(len(rows), len(rows[0]))
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "#":
                g.cell_type[r * g.cols + c] = SHELF
            elif ch.isdigit():
                g.cost[r * g.cols + c] = int(ch)
    return g


def test_handcrafted_5x5():
    g = grid_from([".....",
                   ".###.",
                   ".#...",
                   ".#.#.",
                   "....."])
    for algo in ALGOS:
        res = algo(g, 0, 24)
        assert res.found and res.cost == 8 and len(res.path) == 9
        assert is_valid_path(g, res.path)


def test_handcrafted_weighted():
    g = grid_from(["19991",
                   "11111"])
    # straight along top row costs (1+9)/2+9+9+(9+1)/2 = 28; going down costs 6
    assert dijkstra(g, 0, 4).cost == 6
    assert astar(g, 0, 4).cost == 6
    assert bfs(g, 0, 4).cost == 28  # BFS ignores costs, reports real cost


def test_bfs_equals_dijkstra_unit():
    rng = random.Random(42)
    for _ in range(200):
        g = random_grid(rng, rng.randint(5, 15), rng.randint(5, 15), 0.3, weighted=False)
        s, t = random_pair(rng, g)
        a, b = bfs(g, s, t), dijkstra(g, s, t)
        assert a.found == b.found
        if a.found:
            assert a.cost == b.cost


def test_astar_equals_dijkstra_weighted():
    rng = random.Random(7)
    fewer = 0
    for _ in range(200):
        g = random_grid(rng, rng.randint(5, 18), rng.randint(5, 18), 0.25, weighted=True)
        s, t = random_pair(rng, g)
        d, a = dijkstra(g, s, t), astar(g, s, t)
        assert d.found == a.found
        if d.found:
            assert abs(d.cost - a.cost) < 1e-9
            assert abs(path_cost(g, a.path) - a.cost) < 1e-9
            assert is_valid_path(g, a.path) and is_valid_path(g, d.path)
            assert a.path[0] == s and a.path[-1] == t
            assert abs(dijkstra_indexed(g, s, t).cost - d.cost) < 1e-9
        if a.nodes_expanded <= d.nodes_expanded:
            fewer += 1
    assert fewer >= 190  # A* expands no more nodes than Dijkstra (statistically)


def test_dijkstra_all_matches_single():
    rng = random.Random(3)
    g = random_grid(rng, 12, 12, 0.2, weighted=True)
    s, _ = random_pair(rng, g)
    dist, parent = dijkstra_all(g, s)
    for t in range(g.n):
        if g.is_walkable(t):
            r = dijkstra(g, s, t)
            assert (r.cost if r.found else float("inf")) == dist[t]
            if r.found:
                assert path_cost(g, reconstruct(parent, t)) == dist[t]


@pytest.mark.parametrize("algo", ALGOS)
def test_edge_cases(algo):
    g = Grid(5, 5)
    r = algo(g, 7, 7)
    assert r.found and r.path == [7] and r.cost == 0
    g.cell_type[3] = SHELF
    assert not algo(g, 3, 7).found
    assert not algo(g, 7, 3).found
    # enclosed goal
    enc = grid_from([".....", "..#..", ".#.#.", "..#..", "....."])
    assert not algo(enc, 0, 12).found
    # 1x1
    one = Grid(1, 1)
    assert algo(one, 0, 0).found
    # corridor 1xN
    cor = Grid(1, 30)
    res = algo(cor, 0, 29)
    assert res.found and res.cost == 29 and path_to_moves(cor, res.path) == ["R"] * 29
    # fully open
    op = Grid(10, 10)
    assert algo(op, 0, 99).cost == 18
    # fully walled
    wall = Grid(3, 3, cell_type=[SHELF] * 9)
    assert not algo(wall, 0, 8).found


def test_weighted_astar_valid_but_maybe_suboptimal():
    rng = random.Random(11)
    for _ in range(50):
        g = random_grid(rng, 15, 15, 0.2, weighted=True)
        s, t = random_pair(rng, g)
        d, w = dijkstra(g, s, t), astar(g, s, t, weight=1.5)
        assert d.found == w.found
        if d.found:
            assert w.cost >= d.cost - 1e-9 and is_valid_path(g, w.path)


def test_blocked_override():
    g = Grid(3, 3)
    blocked = [False] * 9
    blocked[1] = blocked[4] = blocked[7] = True
    assert not dijkstra(g, 0, 2, blocked).found
    assert dijkstra(g, 0, 2).found
