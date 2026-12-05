"""Circular-array FIFO queue (from-scratch zone)."""
from __future__ import annotations

from typing import Any


class FifoQueue:
    """FIFO queue on a circular array that doubles when full.

    enqueue: amortized O(1); dequeue/peek/len: O(1). Space: O(capacity).
    """

    __slots__ = ("_data", "_head", "_tail", "_size", "_cap")

    def __init__(self, capacity: int = 16) -> None:
        if capacity < 1:
            capacity = 1
        self._cap = capacity
        self._data: list[Any] = [None] * capacity
        self._head = 0  # index of the front element
        self._tail = 0  # index where the next element goes
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        """O(1)."""
        return self._size == 0

    def _grow(self) -> None:
        """Copy elements in queue order into an array twice as big. O(n)."""
        new_cap = self._cap * 2
        new_data: list[Any] = [None] * new_cap
        i = 0
        j = self._head
        while i < self._size:
            new_data[i] = self._data[j]
            j += 1
            if j == self._cap:
                j = 0
            i += 1
        self._data = new_data
        self._head = 0
        self._tail = self._size
        self._cap = new_cap

    def enqueue(self, item: Any) -> None:
        """Add to the back. Amortized O(1)."""
        if self._size == self._cap:
            self._grow()
        self._data[self._tail] = item
        self._tail += 1
        if self._tail == self._cap:
            self._tail = 0
        self._size += 1

    def dequeue(self) -> Any:
        """Remove and return the front. O(1)."""
        if self._size == 0:
            raise IndexError("dequeue from empty queue")
        item = self._data[self._head]
        self._data[self._head] = None  # release the reference
        self._head += 1
        if self._head == self._cap:
            self._head = 0
        self._size -= 1
        return item

    def peek(self) -> Any:
        """Return the front without removing it. O(1)."""
        if self._size == 0:
            raise IndexError("peek from empty queue")
        return self._data[self._head]
