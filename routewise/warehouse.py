"""Warehouse configuration and validation."""


def demo():
    h, w = 12, 16
    blocked = [[False] * w for _ in range(h)]
    costs = [[1] * w for _ in range(h)]
    for r in range(2, 10):
        if r != 6: blocked[r][5] = True
    for c in range(7, 14):
        if c not in (9, 12): blocked[4][c] = True
    for r, c in ((1, 10), (2, 10), (8, 2), (9, 2)):
        costs[r][c] = 3
    return {"width": w, "height": h, "blocked": blocked, "dynamic": [[False]*w for _ in range(h)], "costs": costs,
            "home": (10, 1), "products": [(1, 2), (2, 13), (7, 8), (10, 14)]}


def validate_config(data):
    try:
        width, height = int(data["width"]), int(data["height"])
        home = tuple(data["home"])
        products = [tuple(p) for p in data["products"]]
        if not 2 <= width <= 40 or not 2 <= height <= 30: raise ValueError("Grid must be between 2x2 and 40x30.")
        if len(home) != 2 or any(len(p) != 2 for p in products): raise ValueError("Positions must be row/column pairs.")
        positions = [home] + products
        if len(set(positions)) != len(positions): raise ValueError("Home and products must occupy unique cells.")
        if any(not (0 <= r < height and 0 <= c < width) for r, c in positions): raise ValueError("A position is outside the grid.")
        blocked = data.get("blocked", [[False]*width for _ in range(height)])
        dynamic = data.get("dynamic", [[False]*width for _ in range(height)])
        costs = data.get("costs", [[1]*width for _ in range(height)])
        if len(blocked) != height or len(dynamic) != height or len(costs) != height or any(len(row) != width for row in blocked+dynamic+costs): raise ValueError("Terrain dimensions do not match the grid.")
        if any(not isinstance(v, bool) for row in blocked for v in row): raise ValueError("Blocked cells must be booleans.")
        if any(not isinstance(v, bool) for row in dynamic for v in row): raise ValueError("Dynamic obstacle cells must be booleans.")
        if any(not isinstance(v, int) or v < 1 for row in costs for v in row): raise ValueError("Terrain costs must be positive integers.")
        if any(blocked[r][c] for r, c in positions): raise ValueError("Home and products must be on walkable cells.")
        if any(dynamic[r][c] and not blocked[r][c] for r in range(height) for c in range(width)): raise ValueError("Dynamic obstacles must also be blocked cells.")
        return {"width": width, "height": height, "home": home, "products": products, "blocked": [row[:] for row in blocked], "dynamic": [row[:] for row in dynamic], "costs": [row[:] for row in costs]}
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(str(exc)) from exc
