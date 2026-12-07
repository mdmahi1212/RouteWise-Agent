"""Space-time A*: plan one robot through ordered stops around reserved paths.

A state is (cell, next stop index, tick). Each action moves to a neighbour
or waits, and advances the clock by one tick. Cells that higher-priority
robots occupy at the next tick, and head-on swaps, are rejected.
"""

from src.data_structures.hash_map import HashMap
from src.data_structures.min_heap import MinHeap


def manhattan(left, right):
    return abs(left[0] - right[0]) + abs(left[1] - right[1])


def space_time_astar(graph, start, waypoints, reservations):
    """Return a tuple of cells, one per tick, or None if no schedule exists.

    waypoints: ordered stops; the last one is the robot's home.
    reservations: paths (one cell per tick) of robots planned earlier.
    """
    reservations = tuple(reservations)
    horizon = 0
    for path in reservations:
        if len(path) - 1 > horizon:
            horizon = len(path) - 1
    home = waypoints[-1]
    for path in reservations:
        if path[-1] == home:
            return None

    # The robot may only finish at home after every other robot has left it.
    home_clear = 0
    for path in reservations:
        for tick in range(len(path)):
            if path[tick] == home and tick + 1 > home_clear:
                home_clear = tick + 1

    stop_count = len(waypoints)
    suffix_distance = [0] * stop_count
    for index in range(stop_count - 2, -1, -1):
        suffix_distance[index] = (
            manhattan(waypoints[index], waypoints[index + 1]) + suffix_distance[index + 1]
        )

    def advance_stops(cell, stop, tick):
        while stop < stop_count and cell == waypoints[stop]:
            if stop == stop_count - 1 and tick < home_clear:
                break
            stop += 1
        return stop

    def estimate(cell, stop):
        if stop == stop_count:
            return 0
        return manhattan(cell, waypoints[stop]) + suffix_distance[stop]

    def state_key(cell, stop, tick):
        vertex = graph.coordinate_to_vertex(cell[0], cell[1])
        capped = tick if tick < horizon else horizon
        return (vertex * (stop_count + 1) + stop) * (horizon + 1) + capped

    # Search nodes live in parallel lists; the heap stores node indices.
    node_cell = []
    node_stop = []
    node_tick = []
    node_parent = []

    def add_node(cell, stop, tick, parent):
        node_cell.append(cell)
        node_stop.append(stop)
        node_tick.append(tick)
        node_parent.append(parent)
        return len(node_cell) - 1

    heap = MinHeap()
    earliest = HashMap()
    first_stop = advance_stops(start, 0, 0)
    root = add_node(start, first_stop, 0, -1)
    earliest.put(state_key(start, first_stop, 0), 0)
    heap.insert(((estimate(start, first_stop), 0, (start, first_stop, 0)), root))

    while not heap.is_empty():
        _, node = heap.extract_min()
        cell = node_cell[node]
        stop = node_stop[node]
        tick = node_tick[node]
        if stop == stop_count:
            path = []
            while node != -1:
                path.append(node_cell[node])
                node = node_parent[node]
            path.reverse()
            return tuple(path)

        next_tick = tick + 1
        current_reserved = [path[min(tick, len(path) - 1)] for path in reservations]
        next_reserved = [path[min(next_tick, len(path) - 1)] for path in reservations]
        candidates = [cell]
        for vertex in graph.neighbors(graph.coordinate_to_vertex(cell[0], cell[1])):
            candidates.append(graph.vertex_to_coordinate(vertex))

        for candidate in candidates:
            if candidate in next_reserved:
                continue
            swaps = False
            for index in range(len(reservations)):
                if current_reserved[index] == candidate and next_reserved[index] == cell:
                    swaps = True
                    break
            if swaps:
                continue
            next_stop = advance_stops(candidate, stop, next_tick)
            # After the last reservation ends, arriving later cannot help.
            key = state_key(candidate, next_stop, next_tick)
            known = earliest.get(key)
            if known is not None and known <= next_tick:
                continue
            earliest.put(key, next_tick)
            child = add_node(candidate, next_stop, next_tick, node)
            priority = (
                next_tick + estimate(candidate, next_stop),
                -next_tick,
                (candidate, next_stop, next_tick),
            )
            heap.insert((priority, child))
    return None
