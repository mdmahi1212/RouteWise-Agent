"""Small custom data structures used by the search algorithms."""


class FIFOQueue:
    def __init__(self):
        self.items = []
        self.head = 0

    def push(self, item):
        self.items.append(item)

    def pop(self):
        if self.head >= len(self.items):
            raise IndexError("pop from empty queue")
        item = self.items[self.head]
        self.head += 1
        if self.head > 64 and self.head * 2 > len(self.items):
            self.items = self.items[self.head:]
            self.head = 0
        return item

    def __bool__(self):
        return self.head < len(self.items)


class BinaryMinHeap:
    """Stable min-heap: insertion sequence breaks equal-priority ties."""
    def __init__(self):
        self.items = []
        self.sequence = 0

    def _less(self, a, b):
        return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1])

    def push(self, priority, value):
        item = (priority, self.sequence, value)
        self.sequence += 1
        self.items.append(item)
        i = len(self.items) - 1
        while i:
            p = (i - 1) // 2
            if not self._less(self.items[i], self.items[p]):
                break
            self.items[i], self.items[p] = self.items[p], self.items[i]
            i = p

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty heap")
        root = self.items[0]
        last = self.items.pop()
        if self.items:
            self.items[0] = last
            i = 0
            while True:
                left, right = 2 * i + 1, 2 * i + 2
                smallest = i
                if left < len(self.items) and self._less(self.items[left], self.items[smallest]):
                    smallest = left
                if right < len(self.items) and self._less(self.items[right], self.items[smallest]):
                    smallest = right
                if smallest == i:
                    break
                self.items[i], self.items[smallest] = self.items[smallest], self.items[i]
                i = smallest
        return root[0], root[2]

    def __bool__(self):
        return bool(self.items)
