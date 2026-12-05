"""Tests for the course-aligned pieces: CLRS queue (n slots hold n-1), Stack, DFS, Bellman-Ford, RELAX."""
import random

import pytest

from routewise.core.bellman_ford import bellman_ford
from routewise.core.dfs import dfs
from routewise.core.dijkstra import dijkstra
from routewise.core.fifo_queue import FifoQueue
from routewise.core.path_utils import is_valid_path, path_cost
from routewise.core.relax import initialize_single_source, relax
from routewise.core.stack import Stack
from tests.helpers import random_grid, random_pair


def test_queue_head_tail_wraparound_and_n_minus_1():
    q = FifoQueue(3)                       # 4 slots -> holds 3 items
    for x in (1, 2, 3):
        q.enqueue(x)
    assert q.is_full() and len(q) == 3
    assert q.dequeue() == 1 and q.dequeue() == 2
    q.enqueue(4); q.enqueue(5)            # tail wraps around to the front of the array
    assert q.tail < q.head                 # wrapped
    assert [q.dequeue() for _ in range(3)] == [3, 4, 5]
    assert q.is_empty() and q.head == q.tail


def test_stack_push_pop_underflow():
    s = Stack(2)
    for x in range(5):                     # grows past the initial size
        s.push(x)
    assert s.get_top() == 4 and len(s) == 5
    assert [s.pop() for _ in range(5)] == [4, 3, 2, 1, 0]
    assert s.is_empty()
    with pytest.raises(IndexError, match="underflow|empty"):
        s.pop()


def test_relax():
    d, pi = initialize_single_source(3, 0)
    assert d[0] == 0 and d[1] == float("inf") and pi == [-1, -1, -1]
    assert relax(0, 1, 2.0, d, pi) and d[1] == 2.0 and pi[1] == 0
    assert not relax(0, 1, 5.0, d, pi)    # no improvement -> unchanged


def test_bellman_ford_equals_dijkstra_weighted():
    for seed in range(60):
        rng = random.Random(seed)
        g = random_grid(rng, 9, 11, 0.25, weighted=True)
        s, t = random_pair(rng, g)
        a, b = bellman_ford(g, s, t), dijkstra(g, s, t)
        assert a.found == b.found
        if a.found:
            assert abs(a.cost - b.cost) < 1e-9
            assert is_valid_path(g, a.path) and a.path[0] == s and a.path[-1] == t
            assert a.nodes_expanded >= b.nodes_expanded   # O(V*E) vs O(V log V)


def test_dfs_valid_but_not_shorter_than_dijkstra():
    longer = 0
    for seed in range(60):
        rng = random.Random(seed)
        g = random_grid(rng, 9, 11, 0.25, weighted=False)
        s, t = random_pair(rng, g)
        a, b = dfs(g, s, t), dijkstra(g, s, t)
        assert a.found == b.found
        if a.found:
            assert is_valid_path(g, a.path) and a.path[0] == s and a.path[-1] == t
            assert abs(path_cost(g, a.path) - a.cost) < 1e-9
            assert a.cost >= b.cost - 1e-9
            longer += a.cost > b.cost + 1e-9
    assert longer > 0                      # DFS is visibly NOT a shortest-path algorithm
