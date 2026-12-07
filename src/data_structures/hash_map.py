"""Hash map with separate chaining for non-negative integer keys.

Used by the fleet planner for keyed lookups.
Callers encode composite keys (for example a cell and a time step) into one
integer before using the map.
"""


class HashMap:
    _INITIAL_CAPACITY = 16
    _MAX_LOAD_FACTOR = 0.75

    def __init__(self, capacity=_INITIAL_CAPACITY):
        if capacity <= 0:
            raise ValueError("Capacity must be positive.")
        self._buckets = [[] for _ in range(capacity)]
        self._size = 0

    def put(self, key, value):
        """Insert or replace a value. Average O(1)."""
        bucket = self._buckets[self._index(key)]
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return
        bucket.append([key, value])
        self._size += 1
        if self._size > len(self._buckets) * self._MAX_LOAD_FACTOR:
            self._resize(len(self._buckets) * 2)

    def get(self, key, default=None):
        """Return the stored value, or default when absent. Average O(1)."""
        for entry_key, value in self._buckets[self._index(key)]:
            if entry_key == key:
                return value
        return default

    def contains(self, key):
        for entry_key, _ in self._buckets[self._index(key)]:
            if entry_key == key:
                return True
        return False

    def load_factor(self):
        return self._size / len(self._buckets)

    def __len__(self):
        return self._size

    def _index(self, key):
        if not isinstance(key, int) or key < 0:
            raise TypeError("HashMap keys must be non-negative integers.")
        # Multiplicative hashing spreads consecutive keys across buckets.
        return (key * 2654435761) % len(self._buckets)

    def _resize(self, capacity):
        old_buckets = self._buckets
        self._buckets = [[] for _ in range(capacity)]
        for bucket in old_buckets:
            for key, value in bucket:
                self._buckets[self._index(key)].append([key, value])
