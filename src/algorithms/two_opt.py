"""2-opt local optimization using a precomputed distance matrix."""


def _position_for(item_positions, item_id):
    for existing_id, position in item_positions:
        if existing_id == item_id:
            return position
    raise KeyError("Unknown route item ID: " + str(item_id))


def route_distance(route, distance_matrix, item_positions):
    """Calculate start -> pickup sequence -> start distance."""
    if len(route) == 0:
        return 0

    total = distance_matrix[0][_position_for(item_positions, route[0])]
    for index in range(len(route) - 1):
        total += distance_matrix[
            _position_for(item_positions, route[index])
        ][_position_for(item_positions, route[index + 1])]
    total += distance_matrix[_position_for(item_positions, route[-1])][0]
    return total


def two_opt(route, distance_matrix, item_positions):
    """Apply strict 2-opt improvements and return (improved_route, distance)."""
    improved_route = list(route)

    if len(improved_route) < 2:
        distance = route_distance(
            improved_route,
            distance_matrix,
            item_positions,
        )
        return improved_route, distance

    improved = True
    while improved:
        improved = False
        for left in range(len(improved_route) - 1):
            for right in range(left + 1, len(improved_route)):
                candidate = (
                    improved_route[:left]
                    + improved_route[left:right + 1][::-1]
                    + improved_route[right + 1:]
                )

                current_distance = route_distance(
                    improved_route,
                    distance_matrix,
                    item_positions,
                )
                candidate_distance = route_distance(
                    candidate,
                    distance_matrix,
                    item_positions,
                )
                if candidate_distance < current_distance:
                    improved_route = candidate
                    improved = True
                    break
            if improved:
                break

    distance = route_distance(
        improved_route,
        distance_matrix,
        item_positions,
    )
    return improved_route, distance
