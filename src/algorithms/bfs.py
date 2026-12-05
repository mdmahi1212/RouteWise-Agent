"""Breadth-First Search for an unweighted warehouse graph."""

from src.data_structures.queue import Queue


def reconstruct_path(parent, start, goal):
    if start != goal and parent[goal] == -1:
        return None

    path = [goal]
    while path[-1] != start:
        current = path[-1]
        previous = parent[current]
        if previous == -1:
            return None
        path.append(previous)
    path.reverse()
    return path


def bfs(graph, start, goal):
    """Return (coordinate_path, distance, explored_vertex_count)."""
    start_vertex = graph.coordinate_to_vertex(start[0], start[1])
    goal_vertex = graph.coordinate_to_vertex(goal[0], goal[1])

    vertex_count = graph.vertex_count
    queue = Queue(vertex_count)
    visited = [False] * vertex_count
    parent = [-1] * vertex_count
    distance = [-1] * vertex_count
    explored = []

    queue.enqueue(start_vertex)
    visited[start_vertex] = True
    distance[start_vertex] = 0

    while not queue.is_empty():
        vertex = queue.dequeue()
        explored.append(vertex)

        if vertex == goal_vertex:
            break

        for neighbor in graph.neighbors(vertex):
            if not visited[neighbor]:
                visited[neighbor] = True
                parent[neighbor] = vertex
                distance[neighbor] = distance[vertex] + 1
                queue.enqueue(neighbor)

    if not visited[goal_vertex]:
        return None, None, explored

    vertex_path = reconstruct_path(parent, start_vertex, goal_vertex)
    coordinate_path = [
        graph.vertex_to_coordinate(vertex)
        for vertex in vertex_path
    ]
    return coordinate_path, distance[goal_vertex], explored
