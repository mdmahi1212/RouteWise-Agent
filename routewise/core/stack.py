"""Array stack (from-scratch zone) — Lecture 07 / Lab 05 Question 1, CLRS §10.1.

S[1..top] holds the items; top == 0 means empty (index 0 is unused, as in Lab 05's
`self.stack = [None] * (size + 1)`). Used by DFS (dfs.py) instead of recursion, so a
60 × 60 warehouse cannot hit Python's recursion limit.
"""
from __future__ import annotations

from typing import Any


class Stack:
    """PUSH / POP / STACK-EMPTY / get_top, all O(1) (push amortized when growing)."""

    __slots__ = ("stack", "top")

    def __init__(self, size: int = 16) -> None:
        self.stack: list[Any] = [None] * (max(1, size) + 1)
        self.top = 0

    def __len__(self) -> int:
        return self.top

    def is_empty(self) -> bool:
        """STACK-EMPTY(S): top == 0. O(1)."""
        return self.top == 0

    def push(self, x: Any) -> None:
        """PUSH(S, x): top = top + 1; S[top] = x. Grows instead of overflowing."""
        if self.top + 1 == len(self.stack):
            self.stack = self.stack + [None] * len(self.stack)
        self.top += 1
        self.stack[self.top] = x

    def pop(self) -> Any:
        """POP(S): underflow if empty, else top = top - 1 and return S[top + 1]. O(1)."""
        if self.is_empty():
            raise IndexError("pop from empty stack")  # underflow
        x = self.stack[self.top]
        self.stack[self.top] = None
        self.top -= 1
        return x

    def get_top(self) -> Any:
        """Top element without removing it. O(1)."""
        if self.is_empty():
            raise IndexError("get_top from empty stack")
        return self.stack[self.top]
