"""Everything the AI assistant can do in the RouteWise web app.

The model replies with one or more actions. Each action is checked here
(known name, argument types, value ranges, cells inside the grid) and then
run by the browser, in order, through the same functions the buttons use.
"""

import json

PATHFINDERS = ("bfs", "dijkstra", "astar")
PRESETS = ("demo", "aisles", "fleet", "random", "empty")
ITEMS = ("shelf", "obstacle", "pickup", "robot")
VARIANTS = ("crate", "cone", "barrier", "pallet")
TABS = ("run", "compare", "search", "bench", "bigo", "ai")
MAX_CELLS = 400
MAX_ACTIONS = 25

# name -> (description, {param: spec}); spec keys: type, required, enum, min, max, items
_CELL_LIST = {"type": "cells", "required": True}
_RECT = {
    "top": {"type": "row", "required": True}, "left": {"type": "column", "required": True},
    "bottom": {"type": "row", "required": True}, "right": {"type": "column", "required": True},
}
ACTIONS = {
    "get_status": ("Report the current layout, plan and playback state.", {}),
    "new_layout": ("Replace the warehouse with a ready-made layout.", {
        "preset": {"type": "string", "required": True, "enum": PRESETS},
        "size": {"type": "integer", "min": 10, "max": 40},
    }),
    "set_grid_size": ("Change the grid to size x size cells (clears the layout).", {
        "size": {"type": "integer", "required": True, "min": 10, "max": 40},
    }),
    "place": ("Place shelves, obstacles, pickup items or robot homes (max 3 robots) on cells [[row, column], ...].", {
        "item": {"type": "string", "required": True, "enum": ITEMS},
        "cells": _CELL_LIST,
        "variant": {"type": "string", "enum": VARIANTS},
    }),
    "erase": ("Remove whatever is on the given cells.", {"cells": _CELL_LIST}),
    "fill_rect": ("Fill a rectangle of cells with shelves or obstacles.", {
        "item": {"type": "string", "required": True, "enum": ("shelf", "obstacle")}, **_RECT,
        "variant": {"type": "string", "enum": VARIANTS},
    }),
    "erase_rect": ("Clear every shelf, obstacle and pickup in a rectangle.", dict(_RECT)),
    "clear_layout": ("Remove all shelves, obstacles and pickups, keeping the robots.", {}),
    "set_algorithm": ("Choose the shortest-path algorithm used for planning.", {
        "pathfinder": {"type": "string", "required": True, "enum": PATHFINDERS},
    }),
    "set_two_opt": ("Turn 2-opt tour improvement on or off.", {"enabled": {"type": "boolean", "required": True}}),
    "plan_route": ("Plan routes for all robots (optionally choosing the algorithm and 2-opt first).", {
        "pathfinder": {"type": "string", "enum": PATHFINDERS},
        "optimize": {"type": "boolean"},
        "play": {"type": "boolean"},
    }),
    "playback": ("Control the animation.", {
        "command": {"type": "string", "required": True, "enum": ("play", "pause", "step", "reset")},
    }),
    "set_speed": ("Animation speed in tiles per second.", {
        "tiles_per_second": {"type": "number", "required": True, "min": 0.5, "max": 10},
    }),
    "set_view": ("Switch between the 3D view and the 2D map.", {
        "view": {"type": "string", "required": True, "enum": ("3d", "2d")},
    }),
    "follow_robot": ("Make the camera follow robot 1-3, or 0 to stop following.", {
        "robot": {"type": "integer", "required": True, "min": 0, "max": 3},
    }),
    "open_tab": ("Open a tab in the right panel.", {"tab": {"type": "string", "required": True, "enum": TABS}}),
    "run_search": ("Animate one search from robot R1 to a pickup id (e.g. P1) or 'corner'.", {
        "algorithm": {"type": "string", "required": True, "enum": PATHFINDERS},
        "goal": {"type": "string"},
    }),
    "compare": ("Open the side-by-side comparison.", {
        "mode": {"type": "string", "required": True, "enum": ("algorithms", "tour", "fleet")},
        "algorithms": {"type": "list", "items": PATHFINDERS},
        "goal": {"type": "string"},
    }),
    "close_compare": ("Close the comparison view.", {}),
    "run_benchmark": ("Run the benchmark (10x10 to 80x80) in the Benchmark tab.", {}),
    "save_layout": ("Save the current layout under a name.", {"name": {"type": "string", "required": True}}),
    "load_layout": ("Load a saved layout by name.", {"name": {"type": "string", "required": True}}),
    # Kept for older prompts and clients.
    "add_obstacle": ("Block one cell.", {"row": {"type": "row", "required": True}, "column": {"type": "column", "required": True}}),
    "remove_obstacle": ("Unblock one cell.", {"row": {"type": "row", "required": True}, "column": {"type": "column", "required": True}}),
}


def _json_schema(spec):
    kind = spec["type"]
    if kind in ("row", "column", "integer"):
        schema = {"type": "integer"}
    elif kind == "number":
        schema = {"type": "number"}
    elif kind == "boolean":
        schema = {"type": "boolean"}
    elif kind == "cells":
        schema = {"type": "array", "items": {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}}
    elif kind == "list":
        schema = {"type": "array", "items": {"type": "string", "enum": list(spec["items"])}}
    else:
        schema = {"type": "string"}
    if "enum" in spec:
        schema["enum"] = list(spec["enum"])
    if "min" in spec:
        schema["minimum"] = spec["min"]
    if "max" in spec:
        schema["maximum"] = spec["max"]
    return schema


def tool_definitions():
    """OpenAI-style function tools for every action."""
    tools = []
    for name, (description, params) in ACTIONS.items():
        if name in ("add_obstacle", "remove_obstacle"):
            continue
        tools.append({"type": "function", "function": {
            "name": name, "description": description,
            "parameters": {"type": "object", "properties": {p: _json_schema(s) for p, s in params.items()},
                           "required": [p for p, s in params.items() if s.get("required")]},
        }})
    return tools


def catalogue():
    """One line per action, for models that answer in plain text."""
    lines = []
    for name, (description, params) in ACTIONS.items():
        if name in ("add_obstacle", "remove_obstacle"):
            continue
        args = []
        for p, s in params.items():
            kind = "|".join(s["enum"]) if "enum" in s else ("[[row,col],...]" if s["type"] == "cells" else s["type"])
            args.append(p + ("" if s.get("required") else "?") + ": " + kind)
        lines.append(f"- {name}({', '.join(args)}): {description}")
    return "\n".join(lines)


def _int(value):
    return type(value) is int


def validate(name, arguments, rows, columns):
    """Return a clean {"name", "arguments"} dict, or raise ValueError."""
    if name not in ACTIONS:
        raise ValueError(f"Unknown action: {name}")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except json.JSONDecodeError as error:
            raise ValueError("Action arguments are not valid JSON.") from error
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ValueError("Action arguments must be an object.")
    params = ACTIONS[name][1]
    unknown = set(arguments) - set(params)
    if unknown:
        raise ValueError(f"{name} does not take: {', '.join(sorted(unknown))}")
    clean = {}
    for param, spec in params.items():
        if param not in arguments or arguments[param] is None:
            if spec.get("required"):
                raise ValueError(f"{name} needs '{param}'.")
            continue
        value = arguments[param]
        kind = spec["type"]
        if kind in ("row", "column"):
            limit = rows if kind == "row" else columns
            if not _int(value) or not 0 <= value < limit:
                raise ValueError(f"{param} must be a whole number from 0 to {limit - 1}.")
        elif kind == "integer":
            if not _int(value):
                raise ValueError(f"{param} must be a whole number.")
        elif kind == "number":
            if type(value) not in (int, float):
                raise ValueError(f"{param} must be a number.")
        elif kind == "boolean":
            if type(value) is not bool:
                raise ValueError(f"{param} must be true or false.")
        elif kind == "string":
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{param} must be text.")
            value = value.strip()[:80]
        elif kind == "cells":
            if not isinstance(value, list) or not value or len(value) > MAX_CELLS:
                raise ValueError(f"{param} must list 1 to {MAX_CELLS} cells.")
            cells = []
            for cell in value:
                if not (isinstance(cell, (list, tuple)) and len(cell) == 2 and _int(cell[0]) and _int(cell[1])):
                    raise ValueError("Each cell must be [row, column].")
                if not (0 <= cell[0] < rows and 0 <= cell[1] < columns):
                    raise ValueError(f"Cell {list(cell)} is outside the {rows} x {columns} grid.")
                cells.append([cell[0], cell[1]])
            value = cells
        elif kind == "list":
            if not isinstance(value, list) or any(v not in spec["items"] for v in value):
                raise ValueError(f"{param} must be a list of {', '.join(spec['items'])}.")
        if "enum" in spec and value not in spec["enum"]:
            raise ValueError(f"{param} must be one of: {', '.join(spec['enum'])}.")
        if "min" in spec and value < spec["min"] or "max" in spec and value > spec["max"]:
            raise ValueError(f"{param} must be between {spec.get('min')} and {spec.get('max')}.")
        clean[param] = value
    if name in ("fill_rect", "erase_rect"):
        if clean["top"] > clean["bottom"] or clean["left"] > clean["right"]:
            raise ValueError("The rectangle's top/left must not be past its bottom/right.")
    if name == "compare" and "algorithms" in clean and len(set(clean["algorithms"])) < 2:
        raise ValueError("Compare needs at least two different algorithms.")
    return {"name": name, "arguments": clean}


def validate_many(raw_actions, rows, columns):
    """Validate a list of (name, arguments). Returns (actions, errors)."""
    actions, errors = [], []
    for name, arguments in raw_actions[:MAX_ACTIONS]:
        try:
            actions.append(validate(name, arguments, rows, columns))
        except ValueError as error:
            errors.append(f"{name}: {error}")
    return actions, errors
