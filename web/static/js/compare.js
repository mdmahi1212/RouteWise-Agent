// Side-by-side comparison: 2 or 3 panels animated on one shared clock.
//   algorithms: BFS vs Dijkstra vs A* searching the same start and goal
//   tour:       Nearest Neighbor vs Nearest Neighbor + 2-opt (robot R1)
//   fleet:      the same pickups done by 1, 2 and 3 robots
import { Map2D, poseAt } from "./map2d.js";
import { ALGO_COLORS, ALGO_NAMES, COLORS, ROBOT_COLORS } from "./palette.js";

const SEARCH_SECONDS = 5;
const DRIVE_SECONDS = 9;

export class ComparisonView {
  constructor({ root, panels, title, subtitle, replay, close, onClose }) {
    this.root = root;
    this.panelsEl = panels;
    this.titleEl = title;
    this.subtitleEl = subtitle;
    this.onClose = onClose;
    this.panels = [];
    this.running = false;
    replay.addEventListener("click", () => this.replay());
    close.addEventListener("click", () => this.close());
    const loop = (now) => {
      const dt = Math.min(0.1, (now - (this.last || now)) / 1000);
      this.last = now;
      if (!this.root.hidden) this._frame(dt);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  get isOpen() {
    return !this.root.hidden;
  }

  close() {
    this.root.hidden = true;
    this.onClose?.();
  }

  replay() {
    this.t = 0;
    for (const p of this.panels) p.finished = false;
  }

  // panels: [{ name, color, kind, ...data }]
  open(kind, title, subtitle, panels, base) {
    this.kind = kind;
    this.base = base;
    this.titleEl.textContent = title;
    this.subtitleEl.textContent = subtitle;
    this.panelsEl.innerHTML = "";
    this.panelsEl.style.gridTemplateColumns = `repeat(${panels.length}, 1fr)`;
    this.root.hidden = false;

    this.panels = panels.map((data) => {
      const el = document.createElement("div");
      el.className = "cmp-panel";
      el.innerHTML = `
        <header><i class="sw" style="background:${data.color}"></i><span class="name">${data.name}</span>
          <span class="badge" hidden></span><span class="live"></span></header>
        <div class="canvas-wrap"><canvas></canvas></div>
        <footer>${data.stats.map(([label]) => `<div><span>${label}</span><b>–</b></div>`).join("")}</footer>`;
      this.panelsEl.append(el);
      return {
        ...data,
        el,
        map: new Map2D(el.querySelector("canvas"), { padding: 22, labels: true }),
        live: el.querySelector(".live"),
        badge: el.querySelector(".badge"),
        values: [...el.querySelectorAll("footer b")],
      };
    });

    // Every panel runs at the same rate, so less work finishes sooner.
    if (kind === "algorithms") {
      const most = Math.max(...this.panels.map((p) => p.explored.length));
      this.rate = Math.max(30, most / SEARCH_SECONDS);
    } else {
      const longest = Math.max(...this.panels.map((p) => p.makespan));
      this.rate = Math.max(3, longest / DRIVE_SECONDS);
    }
    this._badges();
    this.replay();
  }

  _badges() {
    const metric = (p) => p.score;
    const best = Math.min(...this.panels.map(metric));
    const allSame = this.panels.every((p) => metric(p) === best);
    for (const p of this.panels) {
      p.badge.hidden = true;
      if (allSame) {
        p.badge.textContent = "Tie";
        p.badge.className = "badge neutral";
      } else if (metric(p) === best) {
        p.badge.textContent = p.winLabel;
        p.badge.className = "badge";
      }
      p.showBadge = allSame || metric(p) === best;
    }
  }

  _frame(dt) {
    this.t += dt;
    for (const p of this.panels) {
      if (this.kind === "algorithms") this._drawSearch(p);
      else this._drawDrive(p);
      if (p.finished) {
        p.badge.hidden = !p.showBadge;
        p.stats.forEach(([, value], i) => { p.values[i].textContent = value; });
      } else {
        p.badge.hidden = true;
      }
    }
  }

  _drawSearch(p) {
    const count = Math.min(p.explored.length, Math.floor(this.t * this.rate));
    const doneAt = p.explored.length / this.rate;
    p.finished = count >= p.explored.length;
    let path = null;
    if (p.finished && p.path) {
      const progress = Math.min(1, (this.t - doneAt) / 0.6);
      path = { cells: p.path.slice(0, Math.max(2, Math.ceil(p.path.length * progress))), color: COLORS.path };
    }
    p.live.textContent = p.finished ? `${p.explored.length} cells` : `Exploring… ${count}`;
    p.map.draw({
      ...this.base,
      explored: { cells: p.explored, count, color: p.color },
      path,
      goal: p.goal,
      robots: [{ r: p.start[0], c: p.start[1], color: ROBOT_COLORS[0], label: "R1" }],
      routes: [],
    });
  }

  _drawDrive(p) {
    const tick = Math.min(p.makespan, this.t * this.rate);
    p.finished = tick >= p.makespan;
    const robots = p.routes.map((route, i) => {
      const pose = poseAt(route, tick);
      return { ...pose, color: ROBOT_COLORS[i], label: "R" + (i + 1) };
    });
    // Pickups count as collected once their robot has reached them.
    const done = new Set();
    for (const entry of p.collect) if (entry.tick <= tick) done.add(entry.id);
    const pickups = this.base.pickups.map((x) => ({
      ...x,
      done: done.has(x.id),
      ownerColor: ROBOT_COLORS[p.owners.get(x.id)],
    }));
    const k = Math.floor(tick);
    p.live.textContent = p.finished ? `Done at tick ${p.makespan}` : `Tick ${k} / ${p.makespan}`;
    p.map.draw({
      ...this.base,
      homes: p.homes,
      pickups,
      robots,
      routes: p.routes.map((route, i) => ({ cells: route.slice(Math.min(k, route.length - 1)), color: ROBOT_COLORS[i] })),
    });
  }
}

// Helpers used by main.js to turn API results into panels.
export function searchPanels(results, times, start, goal) {
  return results.map((r) => ({
    name: ALGO_NAMES[r.algorithm],
    color: ALGO_COLORS[r.algorithm],
    explored: r.explored,
    path: r.path,
    start,
    goal,
    score: r.explored.length,
    winLabel: "Fewest cells",
    stats: [
      ["Cells explored", String(r.explored.length)],
      ["Path length", r.distance == null ? "None" : String(r.distance)],
      ["Avg. time", times[r.algorithm] == null ? "–" : times[r.algorithm].toFixed(3) + " ms"],
    ],
  }));
}

export function drivePanel(name, color, plan, homes, pickups, winLabel) {
  const owners = new Map();
  const collect = [];
  plan.robots.forEach((robot, i) => {
    robot.pickups.forEach((id) => owners.set(id, i));
    const pending = new Set(robot.pickups);
    robot.route.forEach(([r, c], tick) => {
      for (const p of pickups) {
        if (pending.has(p.id) && p.r === r && p.c === c) {
          pending.delete(p.id);
          collect.push({ id: p.id, tick });
        }
      }
    });
  });
  return {
    name,
    color,
    routes: plan.robots.map((r) => r.route),
    homes,
    owners,
    collect,
    makespan: plan.makespan,
    winLabel,
    plan,
  };
}
