"""Nearest Neighbor multi-pickup route construction."""

from src.algorithms.bfs import bfs
from src.algorithms.dijkstra import dijkstra
from src.algorithms.astar import astar


def nearest_neighbor(graph, start, item_ids, grid, pathfinder="bfs"):
    """Return (ordered_item_ids, total_distance, coordinate_route)."""
    if len(item_ids) == 0:
        return [], 0, [start]

    normalized_pathfinder = pathfinder.lower()
    if normalized_pathfinder == "bfs":
        algorithm = bfs
    elif normalized_pathfinder == "dijkstra":
        algorithm = dijkstra
    elif normalized_pathfinder == "astar":
        algorithm = astar
    else:
        raise ValueError("Unknown pathfinding algorithm.")

    remaining = list(item_ids)
    current = start
    ordered = []
    coordinate_route = [start]
    total_distance = 0

    while remaining:
        nearest_id = None
        nearest_coordinate = None
        nearest_path = None
        nearest_distance = float("inf")

        for item_id in remaining:
            coordinate = grid.get_pickup_coordinate(item_id)
            path, distance, _ = algorithm(graph, current, coordinate)
            if path is not None and distance < nearest_distance:
                nearest_id = item_id
                nearest_coordinate = coordinate
                nearest_path = path
                nearest_distance = distance

        if nearest_id is None:
            return ordered, float("inf"), None

        ordered.append(nearest_id)
        remaining.remove(nearest_id)
        current = nearest_coordinate
        total_distance += nearest_distance
        if len(coordinate_route) > 0:
            coordinate_route.extend(nearest_path[1:])

    return_to_start, return_distance, _ = algorithm(graph, current, start)
    if return_to_start is None:
        return ordered, float("inf"), None

    total_distance += return_distance
    coordinate_route.extend(return_to_start[1:])
    return ordered, total_distance, coordinate_route
