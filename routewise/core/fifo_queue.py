"""Circular-array FIFO queue (from-scratch zone).

Follows the course queue (Lecture 07 "Elementary Data Structures", Lab 05 Question 2,
CLRS §10.1 ENQUEUE / DEQUEUE): an array Q of n slots with two indices
    head  - index of the front element
    tail  - index where the next element is written
both wrapping around ("circular"). The queue is EMPTY when head == tail and FULL when
head == tail + 1 (mod n), so an array of n slots stores at most n - 1 items: one slot is
always left free so that "empty" and "full" can be told apart without a size counter.

Difference from the textbook version: instead of reporting OVERFLOW when full, enqueue
doubles the array (amortized O(1)), because BFS on a big warehouse must never fail.
"""
from __future__ import annotations

from typing import Any


class FifoQueue:
    """Circular FIFO queue with head/tail indices (n slots hold n - 1 items).

    ENQUEUE: amortized O(1) (O(n) only when the array doubles);
    DEQUEUE / peek / is_empty / len: O(1). Space: O(n).
    """

    __slots__ = ("_q", "head", "tail")

    def __init__(self, capacity: int = 16) -> None:
        # capacity = number of items; one extra slot keeps "full" != "empty"
        if capacity < 1:
            capacity = 1
        self._q: list[Any] = [None] * (capacity + 1)
        self.head = 0
        self.tail = 0

    def __len__(self) -> int:
        """Number of stored items: (tail - head) mod n. O(1)."""
        n = len(self._q)
        return (self.tail - self.head + n) % n

    def is_empty(self) -> bool:
        """QUEUE-EMPTY: head == tail. O(1)."""
        return self.head == self.tail

    def is_full(self) -> bool:
        """Full when head == tail + 1 (mod n). O(1)."""
        return self.head == (self.tail + 1) % len(self._q)

    def _grow(self) -> None:
        """Copy the n - 1 items in queue order into an array twice as big. O(n)."""
        old = self._q
        n = len(old)
        new_q: list[Any] = [None] * (2 * n)
        k = 0
        i = self.head
        while i != self.tail:
            new_q[k] = old[i]
            k += 1
            i = (i + 1) % n
        self._q = new_q
        self.head = 0
        self.tail = k

    def enqueue(self, x: Any) -> None:
        """ENQUEUE(Q, x): Q[tail] = x; tail = tail + 1 (wrapping). Amortized O(1)."""
        if self.is_full():
            self._grow()  # textbook: "error: overflow"
        self._q[self.tail] = x
        self.tail = (self.tail + 1) % len(self._q)

    def dequeue(self) -> Any:
        """DEQUEUE(Q): x = Q[head]; head = head + 1 (wrapping). O(1)."""
        if self.is_empty():
            raise IndexError("dequeue from empty queue")  # underflow
        x = self._q[self.head]
        self._q[self.head] = None  # release the reference
        self.head = (self.head + 1) % len(self._q)
        return x

    def peek(self) -> Any:
        """Front element without removing it (Lab 05 get_front). O(1)."""
        if self.is_empty():
            raise IndexError("peek from empty queue")
        return self._q[self.head]
