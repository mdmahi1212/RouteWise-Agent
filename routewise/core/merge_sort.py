"""Merge sort (from-scratch zone) — Lecture 04 "Merge Sort" / Lab 02 Question 2 / CLRS §2.3.

Divide-and-conquer, top-down and recursive exactly like the lecture:

    MERGE-SORT(A, p, r):
        if p < r:
            q = floor((p + r) / 2)
            MERGE-SORT(A, p, q)
            MERGE-SORT(A, q + 1, r)
            MERGE(A, p, q, r)

MERGE copies A[p..q] into L and A[q+1..r] into R and repeatedly writes the smaller front
element back into A. The textbook puts an INF sentinel at the end of L and R; we sort by an
arbitrary key (event times, labels...), so we check "is L / R used up?" instead of using a
sentinel. Taking from L when keys are equal (<=) keeps the sort STABLE.

T(n) = 2T(n/2) + Theta(n)  =>  Theta(n log n) time, Theta(n) extra space; recursion depth
is only log2(n), so there is no recursion-limit problem. Used instead of sorted()/.sort().
"""
from __future__ import annotations

from typing import Any, Callable


def _identity(x: Any) -> Any:
    return x


def _merge(a: list, keys: list, p: int, q: int, r: int) -> None:
    """MERGE(A, p, q, r): merge sorted A[p..q] and A[q+1..r] (inclusive). Theta(r - p + 1)."""
    left = a[p:q + 1]
    lkeys = keys[p:q + 1]
    right = a[q + 1:r + 1]
    rkeys = keys[q + 1:r + 1]
    n1 = len(left)
    n2 = len(right)
    i = 0
    j = 0
    k = p
    while k <= r:
        if j >= n2 or (i < n1 and lkeys[i] <= rkeys[j]):
            a[k] = left[i]
            keys[k] = lkeys[i]
            i += 1
        else:
            a[k] = right[j]
            keys[k] = rkeys[j]
            j += 1
        k += 1


def _merge_sort(a: list, keys: list, p: int, r: int) -> None:
    """MERGE-SORT(A, p, r)."""
    if p < r:
        q = (p + r) // 2
        _merge_sort(a, keys, p, q)
        _merge_sort(a, keys, q + 1, r)
        _merge(a, keys, p, q, r)


def merge_sort(items: list, key_fn: Callable[[Any], Any] | None = None) -> list:
    """Return a new list sorted ascending by key_fn (stable). Theta(n log n) time, Theta(n) space."""
    key = key_fn if key_fn is not None else _identity
    a = items[:]
    keys = [key(x) for x in a]
    _merge_sort(a, keys, 0, len(a) - 1)
    return a
