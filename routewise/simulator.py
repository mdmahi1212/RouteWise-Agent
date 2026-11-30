"""Observe-Decide-Act discrete simulator."""
from .algorithms import find_path, optimize_order, route_cost
from .warehouse import demo, validate_config


class Simulator:
    def __init__(self): self.configure(demo())

    def configure(self, config):
        self.map = validate_config(config)
        self.reset()

    def reset(self):
        self.robot = tuple(self.map["home"])
        self.collected = []
        self.status, self.algorithm, self.strategy = "idle", "astar", "optimized"
        self.order, self.target, self.route = list(self.map["products"]), None, []
        self.travel_steps = self.travel_cost = self.search_nodes = self.planning_ms = self.replans = 0
        self.log = ["Warehouse ready at Home."]

    def plan(self, replan=False):
        was_paused = self.status == "paused"
        available = [p for p in self.map["products"] if p not in self.collected]
        if self.strategy == "optimized":
            self.order, _ = optimize_order(self.map["blocked"], self.map["costs"], self.robot, available, self.map["home"], self.algorithm)
            if len(self.order) != len(available):
                missed = [p for p in available if p not in self.order]
                self.status = "unreachable"
                self.target = missed[0] if missed else None
                self.log.append("Unreachable products: " + ", ".join(map(str, missed)) + ".")
                return False
        else:
            self.order = available
        self.order = [p for p in self.order if p in available]
        self.target = self.order[0] if self.order else self.map["home"]
        result = find_path(self.map["blocked"], self.map["costs"], self.robot, self.target, self.algorithm)
        self.search_nodes += result["explored"]; self.planning_ms += result["elapsed_ms"]
        if not result["found"]:
            self.status = "unreachable"
            self.log.append("Unreachable target: %s." % (self.target,))
            return False
        self.route = result["path"]
        self.status = "paused" if was_paused else "running"
        self.log.append(("Replanned from robot position " if replan else "Planned route to ") + str(self.target) + ".")
        return True

    def start(self, algorithm="astar", strategy="optimized"):
        if algorithm not in ("bfs", "dijkstra", "astar") or strategy not in ("fixed", "optimized"):
            raise ValueError("Invalid algorithm or pickup strategy.")
        self.algorithm, self.strategy = algorithm, strategy
        return self.plan()

    def tick(self):
        if self.status != "running": return
        if len(self.route) < 2:
            self._arrive()
            return
        nxt = self.route[1]
        if self.map["blocked"][nxt[0]][nxt[1]]:
            self.replans += 1; self.plan(True); return
        self.robot = nxt
        self.travel_steps += 1; self.travel_cost += self.map["costs"][nxt[0]][nxt[1]]
        self.route = self.route[1:]
        if self.robot == self.target: self._arrive()

    def _arrive(self):
        if self.target in self.map["products"] and self.target not in self.collected:
            self.collected.append(self.target); self.log.append("Collected product at %s." % (self.target,))
            self.plan()
        elif self.target == self.map["home"]:
            self.status = "completed"; self.log.append("Returned Home; run completed.")

    def obstacle(self, row, col, blocked=True):
        if not (0 <= row < self.map["height"] and 0 <= col < self.map["width"]): raise ValueError("Obstacle is outside the grid.")
        cell = (row, col)
        if blocked and (cell == self.robot or cell == self.map["home"] or cell in self.map["products"]): raise ValueError("Cannot block the robot, Home, or a product.")
        if blocked and self.map["blocked"][row][col] and not self.map["dynamic"][row][col]: raise ValueError("That cell is already a permanent shelf.")
        if not blocked and not self.map["dynamic"][row][col]: raise ValueError("There is no removable dynamic obstacle at that cell.")
        self.map["blocked"][row][col] = bool(blocked)
        self.map["dynamic"][row][col] = bool(blocked)
        self.log.append(("Obstacle added at " if blocked else "Obstacle removed at ") + str(cell) + ".")
        if self.status in ("running", "paused"):
            self.replans += 1; self.plan(True)

    def state(self):
        return {"map": self.map, "robot": self.robot, "collected": self.collected, "status": self.status,
                "algorithm": self.algorithm, "strategy": self.strategy, "order": self.order, "target": self.target,
                "route": self.route, "travel_steps": self.travel_steps, "travel_cost": self.travel_cost,
                "search_nodes": self.search_nodes, "planning_ms": round(self.planning_ms, 3), "replans": self.replans, "log": self.log[-100:]}
