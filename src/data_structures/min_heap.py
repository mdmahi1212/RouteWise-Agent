"""Custom binary min-heap."""


class MinHeap:
    def __init__(self):
        self.items = []

    def insert(self, item):
        self.items.append(item)
        self._sift_up(len(self.items) - 1)

    def extract_min(self):
        if self.is_empty():
            raise IndexError("Min-heap is empty.")

        minimum = self.items[0]
        last = self.items.pop()
        if self.items:
            self.items[0] = last
            self._sift_down(0)
        return minimum

    def is_empty(self):
        return len(self.items) == 0

    def __len__(self):
        return len(self.items)

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if self.items[parent][0] <= self.items[index][0]:
                break
            self.items[parent], self.items[index] = (
                self.items[index],
                self.items[parent],
            )
            index = parent

    def _sift_down(self, index):
        length = len(self.items)
        while True:
            left = index * 2 + 1
            right = left + 1
            smallest = index

            if left < length and self.items[left][0] < self.items[smallest][0]:
                smallest = left
            if right < length and self.items[right][0] < self.items[smallest][0]:
                smallest = right
            if smallest == index:
                return

            self.items[index], self.items[smallest] = (
                self.items[smallest],
                self.items[index],
            )
            index = smallest
