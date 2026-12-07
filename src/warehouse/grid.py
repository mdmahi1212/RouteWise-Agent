"""Warehouse grid and cell validation."""

FREE = 0
SHELF = 1
OBSTACLE = 2
PICKUP = 3
START = 4

BLOCKED = (SHELF, OBSTACLE)


class WarehouseGrid:
    """A two-dimensional warehouse represented by integer cell values."""

    def __init__(self, rows=20, columns=20, layout=None):
        if rows <= 0 or columns <= 0:
            raise ValueError("Rows and columns must be positive.")

        self.rows = rows
        self.columns = columns

        if layout is None:
            self.cells = [[FREE for _ in range(columns)] for _ in range(rows)]
        else:
            if len(layout) != rows:
                raise ValueError("Layout row count does not match grid rows.")
            if any(len(row) != columns for row in layout):
                raise ValueError("Layout column count does not match grid columns.")
            self.cells = [row[:] for row in layout]

        self.start = None
        self.extra_robot_starts = ()
        self.pickups = []

    def set_robot_starts(self, extra_starts):
        """Set the optional second and third home cells."""
        extra_starts = tuple(tuple(cell) for cell in extra_starts)
        starts = (self.start,) + extra_starts
        if self.start is None or len(starts) > 3 or _has_duplicates(starts):
            raise ValueError("Choose one to three distinct robot start cells.")
        for row, column in starts:
            self._validate_accessible_coordinate(row, column)
        self.extra_robot_starts = extra_starts

    def is_inside(self, row, column):
        return 0 <= row < self.rows and 0 <= column < self.columns

    def is_walkable(self, row, column):
        if not self.is_inside(row, column):
            return False
        return self.cells[row][column] not in BLOCKED

    def set_start(self, row, column):
        self._validate_accessible_coordinate(row, column)
        if (row, column) in self.extra_robot_starts:
            raise ValueError("Robot start cells must be distinct.")
        if self.start is not None:
            old_row, old_column = self.start
            if self.cells[old_row][old_column] == START:
                self.cells[old_row][old_column] = FREE

        self.start = (row, column)
        self.cells[row][column] = START

    def add_pickup(self, item_id, row, column):
        self._validate_accessible_coordinate(row, column)
        if self.cells[row][column] not in (FREE, START):
            raise ValueError("Pickup location must be free or the start location.")

        for existing_id, existing_row, existing_column in self.pickups:
            if existing_id == item_id:
                raise ValueError("Pickup item ID must be unique.")
            if existing_row == row and existing_column == column:
                raise ValueError("A cell cannot contain more than one pickup.")

        self.pickups.append((item_id, row, column))
        self.cells[row][column] = PICKUP

    def add_obstacle(self, row, column):
        self._validate_coordinate(row, column)
        if self.start == (row, column) or (row, column) in self.extra_robot_starts:
            raise ValueError("The start location cannot be an obstacle.")
        for _, pickup_row, pickup_column in self.pickups:
            if (pickup_row, pickup_column) == (row, column):
                raise ValueError("A pickup location cannot be an obstacle.")
        self.cells[row][column] = OBSTACLE

    def add_shelf(self, row, column):
        self._validate_coordinate(row, column)
        if self.start == (row, column) or (row, column) in self.extra_robot_starts:
                raise ValueError("The start location cannot be a shelf.")
        for _, pickup_row, pickup_column in self.pickups:
                if (pickup_row, pickup_column) == (row, column):
                    raise ValueError("A pickup location cannot be a shelf.")
        if self.cells[row][column] != FREE:
                raise ValueError("A shelf can only be placed on a free cell.")
        self.cells[row][column] = SHELF

    def remove_obstacle(self, row, column):
        self._validate_coordinate(row, column)
        if self.cells[row][column] == OBSTACLE:
            self.cells[row][column] = FREE

    def remove_shelf(self, row, column):
        self._validate_coordinate(row, column)
        if self.cells[row][column] == SHELF:
                self.cells[row][column] = FREE

    def get_pickup_coordinate(self, item_id):
        for existing_id, row, column in self.pickups:
            if existing_id == item_id:
                return row, column
        raise KeyError("Unknown pickup item ID: " + str(item_id))

    def remove_pickup(self, item_id):
        for index, pickup in enumerate(self.pickups):
            existing_id, row, column = pickup
            if existing_id == item_id:
                if self.start == (row, column):
                    self.cells[row][column] = START
                else:
                    self.cells[row][column] = FREE
                del self.pickups[index]
                return
        raise KeyError("Unknown pickup item ID: " + str(item_id))

    def _validate_coordinate(self, row, column):
        if not self.is_inside(row, column):
            raise ValueError("Coordinate is outside the warehouse.")

    def _validate_accessible_coordinate(self, row, column):
        self._validate_coordinate(row, column)
        if not self.is_walkable(row, column):
            raise ValueError("Coordinate is blocked.")



def _has_duplicates(cells):
    for left in range(len(cells)):
        for right in range(left + 1, len(cells)):
            if cells[left] == cells[right]:
                return True
    return False
