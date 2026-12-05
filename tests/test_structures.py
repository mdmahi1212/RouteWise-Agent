import random

import pytest

from routewise.core.fifo_queue import FifoQueue
from routewise.core.grid import SHELF, Grid
from routewise.core.merge_sort import merge_sort
from routewise.core.min_heap import IndexedMinHeap, MinHeap


def test_fifo_order():
    q = FifoQueue(4)
    for i in range(10):
        q.enqueue(i)
    assert len(q) == 10
    assert q.peek() == 0
    assert [q.dequeue() for _ in range(10)] == list(range(10))
    assert q.is_empty()


def test_fifo_wraparound_and_growth():
    q = FifoQueue(3)
    expected = 0
    nxt = 0
    for cycle in range(200):
        for _ in range(cycle % 5 + 1):
            q.enqueue(nxt)
            nxt += 1
        for _ in range(cycle % 3 + 1):
            if not q.is_empty():
                assert q.dequeue() == expected
                expected += 1
    while not q.is_empty():
        assert q.dequeue() == expected
        expected += 1
    assert expected == nxt


def test_fifo_underflow():
    q = FifoQueue()
    with pytest.raises(IndexError, match="dequeue from empty queue"):
        q.dequeue()


def test_heap_pops_nondecreasing():
    rng = random.Random(1)
    h = MinHeap()
    for i in range(500):
        h.push(rng.randint(0, 50), i, i)
    out = []
    while not h.is_empty():
        out.append(h.pop())
    assert len(out) == 500
    for a, b in zip(out, out[1:]):
        assert (a[0], a[1]) <= (b[0], b[1])


def test_heap_heapify_and_ties():
    h = MinHeap()
    h.heapify([(3, 0, "c"), (1, 5, "b2"), (1, 2, "b1"), (0, 9, "a"), (7, 1, "z")])
    assert h.peek()[2] == "a"
    assert [h.pop()[2] for _ in range(5)] == ["a", "b1", "b2", "c", "z"]


def test_heap_empty_pop():
    with pytest.raises(IndexError):
        MinHeap().pop()


def test_indexed_heap_decrease_key():
    h = IndexedMinHeap(5)
    for i, k in enumerate([5.0, 4.0, 3.0, 2.0, 1.0]):
        h.push(i, k)
    h.decrease_key(0, 0.5)
    assert h.pop() == (0.5, 0)
    assert h.pop() == (1.0, 4)


@pytest.mark.parametrize("data", [[], [1], [3, 1, 2], [5, 5, 1, 5, 0], list(range(20, 0, -1))])
def test_merge_sort(data):
    assert merge_sort(data) == sorted(data)


def test_merge_sort_stable_with_key():
    items = [("b", 2), ("a", 1), ("c", 2), ("d", 1)]
    assert merge_sort(items, lambda x: x[1]) == [("a", 1), ("d", 1), ("b", 2), ("c", 2)]


def test_grid_neighbors_order():
    g = Grid(3, 3)
    assert g.neighbors(4) == [1, 5, 7, 3]  # Up, Right, Down, Left
    g.cell_type[5] = SHELF
    assert g.neighbors(4) == [1, 7, 3]
    assert g.neighbors(0) == [1, 3]
    assert g.rc(5) == (1, 2) and g.cell_id(1, 2) == 5


def test_edge_cost_symmetric():
    g = Grid(1, 2, cost=[1, 4])
    assert g.edge_cost(0, 1) == g.edge_cost(1, 0) == 2.5
