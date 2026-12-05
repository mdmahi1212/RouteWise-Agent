"""Stable merge sort (from-scratch zone). Used instead of sorted()/.sort()."""
from __future__ import annotations

from typing import Any, Callable


def _identity(x: Any) -> Any:
    return x


def merge_sort(items: list, key_fn: Callable[[Any], Any] | None = None) -> list:
    """Return a new sorted list (stable, ascending by key_fn).

    Time O(n log n), space O(n). Bottom-up so there is no recursion limit.
    """
    key = key_fn if key_fn is not None else _identity
    n = len(items)
    src = items[:]
    if n < 2:
        return src
    keys = [key(x) for x in src]
    dst = [None] * n
    dkeys = [None] * n
    width = 1
    while width < n:
        lo = 0
        while lo < n:
            mid = lo + width
            if mid > n:
                mid = n
            hi = lo + 2 * width
            if hi > n:
                hi = n
            i = lo
            j = mid
            k = lo
            while i < mid and j < hi:
                # "<=" on the left keeps equal keys in original order (stable)
                if keys[i] <= keys[j]:
                    dst[k] = src[i]
                    dkeys[k] = keys[i]
                    i += 1
                else:
                    dst[k] = src[j]
                    dkeys[k] = keys[j]
                    j += 1
                k += 1
            while i < mid:
                dst[k] = src[i]
                dkeys[k] = keys[i]
                i += 1
                k += 1
            while j < hi:
                dst[k] = src[j]
                dkeys[k] = keys[j]
                j += 1
                k += 1
            lo = hi
        src, dst = dst, src
        keys, dkeys = dkeys, keys
        width *= 2
    return src
