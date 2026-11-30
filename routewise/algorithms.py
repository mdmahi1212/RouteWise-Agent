"""Grid pathfinding and pickup ordering, implemented with indexed matrices."""
from time import perf_counter
from .structures import FIFOQueue, BinaryMinHeap

DIRECTIONS = ((-1, 0), (0, 1), (1, 0), (0, -1))


def _inside(grid, p):
    return 0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[0])


def _reconstruct(parent, start, goal):
    path, cur = [], goal
    while cur is not None:
        path.append(cur)
        if cur == start:
            path.reverse()
            return path
        cur = parent[cur[0]][cur[1]]
    return []


def find_path(blocked, costs, start, goal, algorithm="astar"):
    t0 = perf_counter()
    h, w = len(blocked), len(blocked[0]) if blocked else 0
    valid = lambda p: isinstance(p, (tuple, list)) and len(p) == 2 and all(isinstance(v, int) for v in p) and 0 <= p[0] < h and 0 <= p[1] < w
    if algorithm not in ("bfs", "dijkstra", "astar") or not valid(start) or not valid(goal):
        return {"found": False, "path": [], "steps": 0, "cost": None, "explored": 0, "elapsed_ms": (perf_counter()-t0)*1000}
    start, goal = tuple(start), tuple(goal)
    if blocked[start[0]][start[1]] or blocked[goal[0]][goal[1]]:
        return {"found": False, "path": [], "steps": 0, "cost": None, "explored": 0, "elapsed_ms": (perf_counter()-t0)*1000}
    if start == goal:
        return {"found": True, "path": [start], "steps": 0, "cost": 0, "explored": 0, "elapsed_ms": (perf_counter()-t0)*1000}
    dist = [[float("inf") for _ in range(w)] for _ in range(h)]
    parent = [[None for _ in range(w)] for _ in range(h)]
    visited = [[False for _ in range(w)] for _ in range(h)]
    dist[start[0]][start[1]] = 0
    if algorithm == "bfs":
        frontier = FIFOQueue(); frontier.push(start)
        queued = [[False for _ in range(w)] for _ in range(h)]
        queued[start[0]][start[1]] = True
        while frontier:
            r, c = frontier.pop()
            if visited[r][c]: continue
            visited[r][c] = True
            if (r, c) == goal: break
            for dr, dc in DIRECTIONS:
                nr, nc = r+dr, c+dc
                if 0 <= nr < h and 0 <= nc < w and not blocked[nr][nc] and not queued[nr][nc]:
                    queued[nr][nc] = True
                    dist[nr][nc] = dist[r][c] + 1
                    parent[nr][nc] = (r, c)
                    frontier.push((nr, nc))
    else:
        frontier = BinaryMinHeap()
        min_cost = min(min(row) for row in costs)
        frontier.push(0, start)
        while frontier:
            _, (r, c) = frontier.pop()
            if visited[r][c]: continue
            visited[r][c] = True
            if (r, c) == goal: break
            for dr, dc in DIRECTIONS:
                nr, nc = r+dr, c+dc
                if not (0 <= nr < h and 0 <= nc < w) or blocked[nr][nc] or visited[nr][nc]: continue
                candidate = dist[r][c] + costs[nr][nc]
                if candidate < dist[nr][nc]:
                    dist[nr][nc] = candidate
                    parent[nr][nc] = (r, c)
                    heuristic = (abs(goal[0]-nr)+abs(goal[1]-nc))*min_cost if algorithm == "astar" else 0
                    frontier.push(candidate+heuristic, (nr, nc))
    path = _reconstruct(parent, start, goal)
    explored = sum(1 for row in visited for v in row if v)
    cost = (len(path)-1) if algorithm == "bfs" else (dist[goal[0]][goal[1]] if path else None)
    return {"found": bool(path), "path": path, "steps": max(0, len(path)-1), "cost": cost, "explored": explored, "elapsed_ms": (perf_counter()-t0)*1000}


def route_cost(blocked, costs, points, algorithm="astar"):
    total = 0
    for i in range(len(points)-1):
        result = find_path(blocked, costs, points[i], points[i+1], algorithm)
        if not result["found"]: return float("inf")
        total += result["cost"]
    return total


def optimize_order(blocked, costs, start, products, home, algorithm="astar"):
    remaining = list(products)
    order, current = [], start
    while remaining:
        best_i, best_cost = -1, float("inf")
        for i, product in enumerate(remaining):
            result = find_path(blocked, costs, current, product, algorithm)
            if result["found"] and result["cost"] < best_cost:
                best_i, best_cost = i, result["cost"]
        if best_i < 0: return order, float("inf")
        current = remaining.pop(best_i)
        order.append(current)
    best = route_cost(blocked, costs, [start] + order + [home], algorithm)
    changed = True
    while changed and len(order) >= 2:
        changed = False
        for i in range(len(order)-1):
            for j in range(i+1, len(order)):
                candidate = order[:i] + list(reversed(order[i:j+1])) + order[j+1:]
                candidate_cost = route_cost(blocked, costs, [start] + candidate + [home], algorithm)
                if candidate_cost < best:
                    order, best, changed = candidate, candidate_cost, True
                    break
            if changed: break
    return order, best
