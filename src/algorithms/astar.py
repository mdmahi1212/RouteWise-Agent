"""A* search using a Manhattan-distance heuristic."""

from src.data_structures.min_heap import MinHeap


def manhattan_distance(row, column, goal_row, goal_column):
    return abs(row - goal_row) + abs(column - goal_column)


def reconstruct_path(parent, start, goal):
    if start != goal and parent[goal] == -1:
        return None

    path = [goal]
    while path[-1] != start:
        previous = parent[path[-1]]
        if previous == -1:
            return None
        path.append(previous)
    path.reverse()
    return path


def astar(graph, start, goal):
    """Return (coordinate_path, cost, explored_vertex_count)."""
    start_vertex = graph.coordinate_to_vertex(start[0], start[1])
    goal_vertex = graph.coordinate_to_vertex(goal[0], goal[1])
    goal_row, goal_column = goal
    vertex_count = graph.vertex_count

    distances = [float("inf")] * vertex_count
    parent = [-1] * vertex_count
    heap = MinHeap()
    explored = []
    sequence = 0

    start_row, start_column = start
    start_priority = manhattan_distance(
        start_row,
        start_column,
        goal_row,
        goal_column,
    )
    distances[start_vertex] = 0
    heap.insert((start_priority, sequence, start_vertex))

    while not heap.is_empty():
        _, _, vertex = heap.extract_min()
        row, column = graph.vertex_to_coordinate(vertex)
        cost = distances[vertex]

        if cost == float("inf"):
            continue

        explored.append(vertex)
        if vertex == goal_vertex:
            break

        for neighbor in graph.neighbors(vertex):
            neighbor_row, neighbor_column = graph.vertex_to_coordinate(neighbor)
            candidate = cost + 1
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                parent[neighbor] = vertex
                priority = candidate + manhattan_distance(
                    neighbor_row,
                    neighbor_column,
                    goal_row,
                    goal_column,
                )
                sequence += 1
                heap.insert((priority, sequence, neighbor))

    if distances[goal_vertex] == float("inf"):
        return None, float("inf"), explored

    vertex_path = reconstruct_path(parent, start_vertex, goal_vertex)
    coordinate_path = [
        graph.vertex_to_coordinate(vertex)
        for vertex in vertex_path
    ]
    return coordinate_path, distances[goal_vertex], explored
