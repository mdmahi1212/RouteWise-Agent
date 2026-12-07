"""Dijkstra's shortest-path algorithm using a custom binary min-heap."""

from src.data_structures.min_heap import MinHeap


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


def dijkstra(graph, start, goal):
    """Return (coordinate_path, cost, explored_vertex_count)."""
    start_vertex = graph.coordinate_to_vertex(start[0], start[1])
    goal_vertex = graph.coordinate_to_vertex(goal[0], goal[1])
    vertex_count = graph.vertex_count

    distances = [float("inf")] * vertex_count
    parent = [-1] * vertex_count
    heap = MinHeap()
    explored = []
    sequence = 0

    distances[start_vertex] = 0
    heap.insert((0, sequence, start_vertex))

    while not heap.is_empty():
        cost, _, vertex = heap.extract_min()
        if cost != distances[vertex]:
            continue

        explored.append(vertex)
        if vertex == goal_vertex:
            break

        for neighbor in graph.neighbors(vertex):
            candidate = cost + 1
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                parent[neighbor] = vertex
                sequence += 1
                heap.insert((candidate, sequence, neighbor))

    if distances[goal_vertex] == float("inf"):
        return None, float("inf"), explored

    vertex_path = reconstruct_path(parent, start_vertex, goal_vertex)
    coordinate_path = [
        graph.vertex_to_coordinate(vertex)
        for vertex in vertex_path
    ]
    return coordinate_path, distances[goal_vertex], explored
