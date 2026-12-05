"""Indexed graph operations for the warehouse grid."""

from src.warehouse.grid import WarehouseGrid


class WarehouseGraph:
    """Converts a warehouse grid into a grid-indexed graph."""

    DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

    def __init__(self, grid):
        if not isinstance(grid, WarehouseGrid):
            raise TypeError("grid must be a WarehouseGrid.")

        self.grid = grid
        self.vertex_count = grid.rows * grid.columns

    def coordinate_to_vertex(self, row, column):
        self.grid._validate_coordinate(row, column)
        return row * self.grid.columns + column

    def vertex_to_coordinate(self, vertex):
        if vertex < 0 or vertex >= self.vertex_count:
            raise ValueError("Vertex is outside the graph.")
        row = vertex // self.grid.columns
        column = vertex % self.grid.columns
        return row, column

    def neighbors(self, vertex):
        row, column = self.vertex_to_coordinate(vertex)
        result = []

        for row_offset, column_offset in self.DIRECTIONS:
            next_row = row + row_offset
            next_column = column + column_offset
            if self.grid.is_walkable(next_row, next_column):
                result.append(self.coordinate_to_vertex(next_row, next_column))

        return result

    def cell_is_reachable(self, start_row, start_column, target_row, target_column):
        if not self.grid.is_walkable(start_row, start_column):
            return False
        if not self.grid.is_walkable(target_row, target_column):
            return False

        start = self.coordinate_to_vertex(start_row, start_column)
        target = self.coordinate_to_vertex(target_row, target_column)
        visited = [False] * self.vertex_count
        queue = [0] * self.vertex_count
        front = 0
        rear = 0
        queue[rear] = start
        rear += 1
        visited[start] = True

        while front < rear:
            vertex = queue[front]
            front += 1
            if vertex == target:
                return True

            for neighbor in self.neighbors(vertex):
                if not visited[neighbor]:
                    visited[neighbor] = True
                    queue[rear] = neighbor
                    rear += 1

        return False

