import random

from routewise.core.distance_matrix import build_distance_matrix
from routewise.core.grid import Grid
from routewise.core.search_result import INF
from routewise.core.tour import (brute_force, fixed_order, held_karp, nearest_neighbor,
                                 permutations, plan_tour, tour_cost, two_opt)
from routewise.io.layout_io import generate_warehouse


def random_D(rng, k):
    """Distance matrix from a real warehouse (symmetric, metric)."""
    w = generate_warehouse(25, 25, seed=rng.randint(0, 10**6), n_products=k)
    pois = [w.start] + [p.cell for p in w.products] + [w.station]
    return build_distance_matrix(w.grid, pois).D, len(w.products)


def test_permutations_own():
    assert len(permutations([1, 2, 3, 4])) == 24
    assert permutations([]) == [[]]


def test_distance_matrix_symmetric_and_paths():
    w = generate_warehouse(20, 20, seed=3, n_products=6)
    pois = [w.start] + [p.cell for p in w.products] + [w.station]
    dm = build_distance_matrix(w.grid, pois)
    m = len(pois)
    for i in range(m):
        assert dm.D[i][i] == 0
        for j in range(m):
            assert dm.D[i][j] == dm.D[j][i]
            if dm.D[i][j] != INF:
                p = dm.path(i, j)
                assert p[0] == pois[i] and p[-1] == pois[j]


def test_strategy_inequalities():
    rng = random.Random(5)
    for _ in range(25):
        k = rng.randint(0, 7)
        D, k = random_D(rng, k)
        nodes = list(range(1, k + 1))
        end = k + 1
        nn = nearest_neighbor(D, 0, nodes, end)
        two = two_opt(D, nn.order)
        hk = held_karp(D, 0, nodes, end)
        bf = brute_force(D, 0, nodes, end)
        for t in (nn, two, hk):
            assert t.order[0] == 0 and t.order[-1] == end
            assert sorted(t.order[1:-1]) == nodes  # each product exactly once
        assert two.cost <= nn.cost + 1e-9
        assert hk.cost <= two.cost + 1e-9
        assert abs(hk.cost - bf.cost) < 1e-9
        assert abs(tour_cost(D, two.order) - two.cost) < 1e-9
        assert len(two.swaps) == 0 or two.sweeps >= 1


def test_two_opt_records_swaps():
    # points on a line visited in a bad order: 2-opt must fix it
    pos = [0, 3, 1, 2, 4]
    D = [[abs(a - b) for b in pos] for a in pos]
    bad = [0, 1, 2, 3, 4]
    t = two_opt(D, bad)
    assert t.cost < tour_cost(D, bad)
    assert t.swaps and all(g > 0 for _, _, g in t.swaps)
    assert t.order[0] == 0 and t.order[-1] == 4


def test_small_k_and_duplicates():
    g = Grid(1, 6)
    pois = [0, 3, 3, 5, 0]  # robot, two products on the same cell, one more, station
    D = build_distance_matrix(g, pois).D
    for s in ("fixed", "nn", "2opt", "optimal"):
        t = plan_tour(D, 0, [1, 2, 3], 4, s)
        assert sorted(t.order[1:-1]) == [1, 2, 3]
    assert plan_tour(D, 0, [], 4, "2opt").order == [0, 4]
    assert plan_tour(D, 0, [1], 4, "optimal").cost == 6
    assert fixed_order(D, 0, [3, 1, 2], 4).cost == 10
