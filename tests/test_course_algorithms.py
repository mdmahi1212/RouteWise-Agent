"""Tests for the course-style pieces: CLRS circular queue (n slots hold n-1) and RELAX."""
from routewise.core.fifo_queue import FifoQueue
from routewise.core.relax import initialize_single_source, relax


def test_queue_head_tail_wraparound_and_n_minus_1():
    q = FifoQueue(3)                       # 4 slots -> holds 3 items
    for x in (1, 2, 3):
        q.enqueue(x)
    assert q.is_full() and len(q) == 3
    assert q.dequeue() == 1 and q.dequeue() == 2
    q.enqueue(4)
    q.enqueue(5)                           # tail wraps around to the front of the array
    assert q.tail < q.head
    assert [q.dequeue() for _ in range(3)] == [3, 4, 5]
    assert q.is_empty() and q.head == q.tail


def test_relax():
    d, pi = initialize_single_source(3, 0)
    assert d[0] == 0 and d[1] == float("inf") and pi == [-1, -1, -1]
    assert relax(0, 1, 2.0, d, pi) and d[1] == 2.0 and pi[1] == 0
    assert not relax(0, 1, 5.0, d, pi)    # no improvement -> unchanged
