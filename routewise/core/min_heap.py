"""Array-based binary min-heap (from-scratch zone).

Entries are (priority, tiebreak, item). Comparison uses priority first, then
tiebreak, so equal priorities pop in a deterministic order.

Decrease-key strategy used by Dijkstra/A*: LAZY DELETION. Instead of
updating an entry in place we push a new one and skip stale entries when
popped (via closed[] / dist[] checks). Same O((V+E) log V) bound, simpler
code, and the heap holds at most O(E) entries.
"""
from __future__ import annotations

from typing import Any


class MinHeap:
    """Binary min-heap. push/pop O(log n), peek O(1), heapify O(n)."""

    __slots__ = ("_a",)

    def __init__(self) -> None:
        self._a: list[tuple] = []

    def __len__(self) -> int:
        return len(self._a)

    def is_empty(self) -> bool:
        """O(1)."""
        return len(self._a) == 0

    def _less(self, i: int, j: int) -> bool:
        """Entry i < entry j by (priority, tiebreak). O(1)."""
        a = self._a[i]
        b = self._a[j]
        if a[0] != b[0]:
            return a[0] < b[0]
        return a[1] < b[1]

    def _swap(self, i: int, j: int) -> None:
        a = self._a
        a[i], a[j] = a[j], a[i]

    def _sift_up(self, i: int) -> None:
        """Move entry i up until the heap property holds. O(log n)."""
        while i > 0:
            parent = (i - 1) // 2
            if self._less(i, parent):
                self._swap(i, parent)
                i = parent
            else:
                return

    def _sift_down(self, i: int) -> None:
        """Move entry i down until the heap property holds. O(log n)."""
        n = len(self._a)
        while True:
            left = 2 * i + 1
            if left >= n:
                return
            smallest = left
            right = left + 1
            if right < n and self._less(right, left):
                smallest = right
            if self._less(smallest, i):
                self._swap(i, smallest)
                i = smallest
            else:
                return

    def push(self, priority: Any, tiebreak: Any, item: Any) -> None:
        """Insert an entry. O(log n)."""
        self._a.append((priority, tiebreak, item))
        self._sift_up(len(self._a) - 1)

    def peek(self) -> tuple:
        """Smallest entry without removing it. O(1)."""
        if not self._a:
            raise IndexError("peek from empty heap")
        return self._a[0]

    def pop(self) -> tuple:
        """Remove and return the smallest (priority, tiebreak, item). O(log n)."""
        a = self._a
        if not a:
            raise IndexError("pop from empty heap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top

    def heapify(self, entries: list[tuple]) -> None:
        """Build the heap from a list of entries bottom-up. O(n)."""
        self._a = entries[:]
        i = len(self._a) // 2 - 1
        while i >= 0:
            self._sift_down(i)
            i -= 1


class IndexedMinHeap:
    """Extension: min-heap over item ids 0..n-1 with true decrease_key.

    pos[item] stores the heap index of each item (-1 if absent).
    push/pop/decrease_key: O(log n). Space O(n).
    """

    __slots__ = ("_items", "_keys", "_pos")

    def __init__(self, n: int) -> None:
        self._items: list[int] = []
        self._keys: list[float] = [0.0] * n
        self._pos: list[int] = [-1] * n

    def __len__(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def contains(self, item: int) -> bool:
        return self._pos[item] != -1

    def _less(self, i: int, j: int) -> bool:
        a = self._items[i]
        b = self._items[j]
        ka = self._keys[a]
        kb = self._keys[b]
        if ka != kb:
            return ka < kb
        return a < b

    def _swap(self, i: int, j: int) -> None:
        it = self._items
        it[i], it[j] = it[j], it[i]
        self._pos[it[i]] = i
        self._pos[it[j]] = j

    def _up(self, i: int) -> None:
        while i > 0:
            p = (i - 1) // 2
            if self._less(i, p):
                self._swap(i, p)
                i = p
            else:
                return

    def _down(self, i: int) -> None:
        n = len(self._items)
        while True:
            l = 2 * i + 1
            if l >= n:
                return
            s = l
            if l + 1 < n and self._less(l + 1, l):
                s = l + 1
            if self._less(s, i):
                self._swap(i, s)
                i = s
            else:
                return

    def push(self, item: int, key: float) -> None:
        """Insert a new item. O(log n)."""
        self._keys[item] = key
        self._items.append(item)
        self._pos[item] = len(self._items) - 1
        self._up(len(self._items) - 1)

    def decrease_key(self, item: int, key: float) -> None:
        """Lower an item's key in place. O(log n)."""
        self._keys[item] = key
        self._up(self._pos[item])

    def pop(self) -> tuple[float, int]:
        """Remove and return (key, item) with the smallest key. O(log n)."""
        if not self._items:
            raise IndexError("pop from empty heap")
        top = self._items[0]
        last = self._items.pop()
        self._pos[top] = -1
        if self._items:
            self._items[0] = last
            self._pos[last] = 0
            self._down(0)
        return self._keys[top], top
