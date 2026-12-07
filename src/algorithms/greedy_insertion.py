"""Greedy insertion: assign pickups to robots to minimise the fleet finish time."""

INFINITY = float("inf")


def greedy_insertion(starts, homes, targets, distance):
    """Assign every target to one robot tour.

    starts, homes: one cell per robot.
    targets: list of (item_id, cell).
    distance(a, b): shortest-path distance between two cells (inf if unreachable).

    Returns (orders, lengths, unreachable_item). orders[r] lists target indices
    in visiting order for robot r and lengths[r] is that tour's length. When a
    target cannot be reached by any robot, unreachable_item is its item ID.

    Each target tries every slot of every tour: O(T * (R + T)) distance calls.
    """
    robot_count = len(starts)
    orders = [[] for _ in range(robot_count)]
    lengths = [distance(starts[robot], homes[robot]) for robot in range(robot_count)]

    for target_index in range(len(targets)):
        item_id, target = targets[target_index]
        best = None
        for robot in range(robot_count):
            stops = [starts[robot]]
            for index in orders[robot]:
                stops.append(targets[index][1])
            stops.append(homes[robot])

            other_finish = 0
            for other in range(robot_count):
                if other != robot and lengths[other] > other_finish:
                    other_finish = lengths[other]

            for slot in range(len(stops) - 1):
                left = stops[slot]
                right = stops[slot + 1]
                extra = distance(left, target) + distance(target, right) - distance(left, right)
                finish = lengths[robot] + extra
                fleet_finish = finish if finish > other_finish else other_finish
                # Prefer the lowest fleet finish, then the least added walking.
                choice = (fleet_finish, extra, finish, robot, slot)
                if best is None or choice < best:
                    best = choice

        _, _, finish, robot, slot = best
        if finish == INFINITY:
            return orders, lengths, item_id
        orders[robot].insert(slot, target_index)
        lengths[robot] = finish

    return orders, lengths, None
