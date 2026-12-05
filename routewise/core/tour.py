"""Pickup-order optimisation (from-scratch zone).

Tour model: OPEN tour with fixed endpoints. Start at the robot (node index
`start`), visit every node in `nodes` exactly once, end at the station (node
index `end`). Cost = sum of D[a][b] along the sequence.

Strategies:
  fixed    - the order the user listed the products (baseline)
  nn       - greedy nearest neighbour, O(k^2)
  2opt     - NN followed by 2-opt segment reversals, O(k^2) per sweep
  optimal  - Held-Karp bitmask DP (Extension), O(2^k k^2), only for k <= 12
"""
from __future__ import annotations

from .search_result import INF

STRATEGIES = ("fixed", "nn", "2opt", "optimal")
HELD_KARP_MAX_K = 12
EPS = 1e-9


class TourPlan:
    """Result of a tour strategy."""

    __slots__ = ("strategy", "order", "cost", "swaps", "sweeps")

    def __init__(self, strategy: str, order: list[int], cost: float,
                 swaps: list[tuple[int, int, float]] | None = None, sweeps: int = 0) -> None:
        self.strategy = strategy
        self.order = order          # node indices, start..end inclusive
        self.cost = cost
        self.swaps = swaps if swaps is not None else []  # (i, j, gain) per accepted 2-opt move
        self.sweeps = sweeps


def tour_cost(D: list[list[float]], tour: list[int]) -> float:
    """Sum of D along the tour. O(len(tour))."""
    total = 0.0
    i = 1
    while i < len(tour):
        total += D[tour[i - 1]][tour[i]]
        i += 1
    return total


def fixed_order(D: list[list[float]], start: int, nodes: list[int], end: int) -> TourPlan:
    """Baseline: visit nodes in the given order. O(k)."""
    order = [start] + nodes[:] + [end]
    return TourPlan("fixed", order, tour_cost(D, order))


def nearest_neighbor(D: list[list[float]], start: int, nodes: list[int], end: int) -> TourPlan:
    """Greedy: always go to the closest unvisited node; ties -> lower index. O(k^2)."""
    k = len(nodes)
    used = [False] * k
    order = [start]
    cur = start
    step = 0
    while step < k:
        best = -1
        best_d = INF
        i = 0
        while i < k:
            if not used[i]:
                d = D[cur][nodes[i]]
                if best == -1 or d < best_d or (d == best_d and nodes[i] < nodes[best]):
                    best = i
                    best_d = d
            i += 1
        used[best] = True
        cur = nodes[best]
        order.append(cur)
        step += 1
    order.append(end)
    return TourPlan("nn", order, tour_cost(D, order))


def two_opt(D: list[list[float]], tour: list[int], max_iterations: int = 1000) -> TourPlan:
    """Improve a tour by reversing segments tour[i..j]; endpoints never move.

    First-improvement with full sweeps; stop after a sweep with no gain or
    after max_iterations sweeps. Each accepted swap is recorded as (i, j, gain).
    Time O(k^2) per sweep, space O(k).
    """
    t = tour[:]
    n = len(t)
    swaps: list[tuple[int, int, float]] = []
    sweeps = 0
    improved = True
    while improved and sweeps < max_iterations:
        improved = False
        sweeps += 1
        i = 1
        while i <= n - 3:
            j = i + 1
            while j <= n - 2:
                a, b, c, d = t[i - 1], t[i], t[j], t[j + 1]
                delta = D[a][c] + D[b][d] - D[a][b] - D[c][d]
                if delta < -EPS:
                    lo, hi = i, j
                    while lo < hi:  # reverse t[i..j] in place
                        t[lo], t[hi] = t[hi], t[lo]
                        lo += 1
                        hi -= 1
                    swaps.append((i, j, -delta))
                    improved = True
                j += 1
            i += 1
    return TourPlan("2opt", t, tour_cost(D, t), swaps, sweeps)


def held_karp(D: list[list[float]], start: int, nodes: list[int], end: int) -> TourPlan:
    """Exact optimal open tour by bitmask DP. Time O(2^k k^2), space O(2^k k).

    Dynamic programming (same idea as the DP lectures: build big answers from small ones).
    A "mask" is a k-bit number: bit j = 1 means nodes[j] has been visited.

        dp[mask][j] = cheapest cost to leave start, visit exactly the nodes in mask,
                      and stand at nodes[j]
        base case:  dp[{j}][j] = D[start][nodes[j]]
        step:       dp[mask + {nxt}][nxt] = min(dp[mask][j] + D[nodes[j]][nodes[nxt]])
        answer:     min over j of dp[all][j] + D[nodes[j]][end]
    par[mask][j] remembers the previous node so the order can be rebuilt.
    """
    k = len(nodes)
    if k > HELD_KARP_MAX_K:
        raise ValueError(f"Held-Karp disabled for k > {HELD_KARP_MAX_K} (exponential growth)")
    if k == 0:
        order = [start, end]
        return TourPlan("optimal", order, tour_cost(D, order))
    full = (1 << k) - 1
    dp = [[INF] * k for _ in range(full + 1)]
    par = [[-1] * k for _ in range(full + 1)]
    # 1) base case: go straight from start to one node
    j = 0
    while j < k:
        dp[1 << j][j] = D[start][nodes[j]]
        j += 1
    # 2) fill the table: from every state, try every node not visited yet
    mask = 1
    while mask <= full:
        j = 0
        while j < k:
            cur = dp[mask][j]
            if cur != INF and (mask >> j) & 1:
                nxt = 0
                while nxt < k:
                    if not (mask >> nxt) & 1:
                        nm = mask | (1 << nxt)
                        val = cur + D[nodes[j]][nodes[nxt]]
                        if val < dp[nm][nxt] - EPS:
                            dp[nm][nxt] = val
                            par[nm][nxt] = j
                    nxt += 1
            j += 1
        mask += 1
    # 3) answer: all nodes visited, then walk to the end station
    best = -1
    best_cost = INF
    j = 0
    while j < k:
        val = dp[full][j] + D[nodes[j]][end]
        if best == -1 or val < best_cost - EPS:
            best = j
            best_cost = val
        j += 1
    # 4) rebuild the order backwards with par[][]
    rev: list[int] = []
    mask = full
    j = best
    while j != -1:
        rev.append(nodes[j])
        pj = par[mask][j]
        mask = mask ^ (1 << j)
        j = pj
    order = [start]
    i = len(rev) - 1
    while i >= 0:
        order.append(rev[i])
        i -= 1
    order.append(end)
    return TourPlan("optimal", order, tour_cost(D, order))


def plan_tour(D: list[list[float]], start: int, nodes: list[int], end: int,
              strategy: str) -> TourPlan:
    """Dispatch to a strategy by name."""
    if strategy == "fixed":
        return fixed_order(D, start, nodes, end)
    if strategy == "nn":
        return nearest_neighbor(D, start, nodes, end)
    if strategy == "2opt":
        return two_opt(D, nearest_neighbor(D, start, nodes, end).order)
    if strategy == "optimal":
        if len(nodes) > HELD_KARP_MAX_K:
            # fall back to the best heuristic for large k
            return two_opt(D, nearest_neighbor(D, start, nodes, end).order)
        return held_karp(D, start, nodes, end)
    raise ValueError(f"unknown strategy '{strategy}'")


def permutations(items: list) -> list[list]:
    """All permutations of items (own generator, no itertools). O(n! * n)."""
    if len(items) <= 1:
        return [items[:]]
    out: list[list] = []
    i = 0
    while i < len(items):
        rest = items[:i] + items[i + 1:]
        for p in permutations(rest):
            out.append([items[i]] + p)
        i += 1
    return out


def brute_force(D: list[list[float]], start: int, nodes: list[int], end: int) -> TourPlan:
    """Exact tour by trying every permutation (for tests, k <= 8). O(k! * k)."""
    best: list[int] = []
    best_cost = INF
    for p in permutations(nodes):
        order = [start] + p + [end]
        c = tour_cost(D, order)
        if not best or c < best_cost - EPS:
            best, best_cost = order, c
    return TourPlan("brute", best, best_cost)
