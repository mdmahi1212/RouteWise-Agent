// RouteWise UI controller: layout editing, planning, playback, views and
// the result tabs. 3D drawing goes through WarehouseScene, 2D through Map2D;
// all algorithms run on the Python server.
import { WarehouseScene } from "./scene.js";
import { Map2D } from "./map2d.js";
import { ComparisonView, drivePanel, searchPanels } from "./compare.js";
import { buildPreset } from "./presets.js";
import { barChart, lineChart } from "./charts.js";
import { initAssistant } from "./assistant.js";
import { ALGO_COLORS, ALGO_NAMES, COLORS, ROBOT_COLORS } from "./palette.js";

const $ = (id) => document.getElementById(id);
const VARIANTS = ["crate", "cone", "barrier", "pallet"];
const TOOL_COLORS = { shelf: COLORS.shelf, obstacle: COLORS.obstacle, pickup: COLORS.pickup, robot: COLORS.brand, erase: "#d6336c" };
const INVALID = "#d6336c";
const key = (r, c) => r + "," + c;

// ---------- state ----------
const state = {
  rows: 20,
  cols: 20,
  cells: new Map(), // "r,c" -> { type: "shelf" | "obstacle", variant }
  pickups: [], // { id, r, c }
  homes: [], // [r, c]
  tool: "shelf",
  variant: "crate",
  algorithm: "astar",
  optimize: false,
  nextPickup: 1,
};

const sim = {
  plan: null,
  routes: [],
  owners: new Map(), // pickup id -> robot index
  collectTicks: [], // [{ id, robot, tick }] for the current plan
  collected: new Set(), // collected in the current plan
  carried: [], // [{ id, robot }] collected before a replan
  time: 0,
  makespan: 0,
  tickOffset: 0,
  playing: false,
  stepTarget: null,
  speed: 2,
  replanPending: false,
  replanned: false,
  busy: false,
  lastTick: -1,
};

// ---------- UI helpers ----------
function log(message, kind = "") {
  const li = document.createElement("li");
  li.className = kind;
  const time = document.createElement("time");
  time.textContent = new Date().toLocaleTimeString();
  li.append(time, message);
  $("log").prepend(li);
  while ($("log").children.length > 200) $("log").lastChild.remove();
}

function toast(message, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = message;
  $("toasts").append(el);
  setTimeout(() => el.classList.add("out"), 3600);
  setTimeout(() => el.remove(), 4000);
}

function setStatus(text, kind = "") {
  $("statusText").textContent = text;
  $("statusPill").dataset.state = kind;
}

function setLoading(text) {
  $("loader").hidden = !text;
  if (text) $("loaderText").textContent = text;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed (" + response.status + ")");
  return data;
}

function segmented(containerId, attribute, onChange) {
  const container = $(containerId);
  container.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    for (const b of container.querySelectorAll("button")) b.classList.toggle("active", b === button);
    onChange(button.dataset[attribute]);
  });
}

const fmt = (value, digits = 0) => (value == null || !isFinite(value) ? "–" : Number(value).toFixed(digits));

// ---------- scene ----------
let scene;
try {
  scene = new WarehouseScene($("view3d"), { onCellClick: handleCellClick, onCellHover: handleHover });
} catch (error) {
  $("webglError").hidden = false;
  throw error;
}
const map2d = new Map2D($("view2d"), { onCellClick: handleCellClick, onCellHover: handleHover, padding: 50 });
const minimap = new Map2D($("minimap"), { padding: 2, rulers: false, labels: false });
let view = "orbit";
let follow = null; // index of the followed robot, or null
let follow2dSpan = 12; // cells across the 2D map while following
let hover = null;
let overlay = null; // search shown on the main map: { cells, count, color, path, goal }

// ---------- layout ----------
function loadLayout(layout) {
  stopPlayback();
  state.rows = layout.rows;
  state.cols = layout.cols;
  state.cells = new Map();
  for (const [r, c, type, variant] of layout.cells) {
    state.cells.set(key(r, c), { type, variant: variant || VARIANTS[(r * 31 + c) % VARIANTS.length] });
  }
  state.pickups = layout.pickups.map((p) => ({ ...p }));
  state.homes = layout.homes.map((h) => [...h]);
  state.nextPickup = 1;

  scene.setGrid(state.rows, state.cols);
  for (const [k, spec] of state.cells) {
    const [r, c] = k.split(",").map(Number);
    scene.setCell(r, c, spec);
  }
  for (const p of state.pickups) scene.setPickup(p.id, p.r, p.c);
  scene.setRobots(state.homes);
  clearPlan();
  $("gridSize").value = String(state.rows);
  refreshLayoutUi();
}

function layoutPayload(positions = null) {
  const shelves = [];
  const obstacles = [];
  for (const [k, spec] of state.cells) {
    const cell = k.split(",").map(Number);
    (spec.type === "shelf" ? shelves : obstacles).push(cell);
  }
  const done = new Set(sim.carried.map((c) => c.id));
  for (const id of sim.collected) done.add(id);
  return {
    rows: state.rows,
    cols: state.cols,
    shelves,
    obstacles,
    pickups: state.pickups.filter((p) => !done.has(p.id)),
    homes: state.homes,
    ...(positions ? { positions } : {}),
  };
}

function refreshLayoutUi() {
  $("hudGrid").textContent = state.rows + " × " + state.cols;
  $("hudRobots").textContent = state.homes.length;
  $("hudPickups").textContent = state.pickups.length;
  for (const id of ["searchGoal", "compareGoal"]) {
    const select = $(id);
    const previous = select.value;
    select.innerHTML = "";
    for (const p of state.pickups) select.add(new Option(`${p.id}  (${p.r}, ${p.c})`, p.id));
    select.add(new Option(`Far corner  (${state.rows - 1}, ${state.cols - 1})`, "__corner"));
    if ([...select.options].some((o) => o.value === previous)) select.value = previous;
  }
  updateTimeline();
}

// ---------- editing ----------
function occupant(r, c) {
  if (state.cells.has(key(r, c))) return state.cells.get(key(r, c)).type;
  if (state.pickups.some((p) => p.r === r && p.c === c)) return "pickup";
  if (state.homes.some(([hr, hc]) => hr === r && hc === c)) return "robot";
  return null;
}

function midRun() {
  return sim.plan && (sim.time > 0 || sim.playing || sim.replanned) && sim.time < sim.makespan;
}

function robotCellsNow() {
  const cells = [];
  sim.routes.forEach((route) => {
    const k = Math.floor(sim.time);
    cells.push(route[Math.min(k, route.length - 1)], route[Math.min(k + 1, route.length - 1)]);
  });
  return cells;
}

function canPlace(r, c, tool) {
  const here = occupant(r, c);
  if (tool === "erase") return here !== null && !(here === "robot" && state.homes.length === 1);
  if (tool === "robot") {
    if (midRun()) return false;
    return here === "robot" ? state.homes.length > 1 : here === null && state.homes.length < 3;
  }
  if (tool === "pickup") return here === null || here === "pickup";
  // Shelves and obstacles.
  if (here === "pickup" || here === "robot") return false;
  if (sim.plan && sim.time > 0) {
    if (robotCellsNow().some((cell) => cell && cell[0] === r && cell[1] === c)) return false;
  }
  return true;
}

function handleHover(cell) {
  hover = null;
  if (!cell) {
    scene.setCursor(null);
    $("hudCell").hidden = true;
    return;
  }
  const [r, c] = cell;
  const ok = canPlace(r, c, state.tool);
  scene.setCursor(cell, ok ? TOOL_COLORS[state.tool] : INVALID);
  hover = { cell, color: ok ? TOOL_COLORS[state.tool] : INVALID };
  $("hudCell").hidden = false;
  const here = occupant(r, c);
  $("hudCellText").textContent = `(${r}, ${c})` + (here ? " · " + here : "");
}

function handleCellClick(r, c, mode) {
  const tool = mode === "erase" ? "erase" : state.tool;
  if (!canPlace(r, c, tool)) {
    const here = occupant(r, c);
    if (tool === "robot" && midRun()) toast("Reset playback before moving robots.", "warn");
    else if (here === "robot" && state.homes.length === 1) toast("The warehouse needs at least one robot.", "warn");
    else if (tool === "robot" && state.homes.length >= 3) toast("RouteWise supports up to three robots.", "warn");
    else if (here) toast(`Cell (${r}, ${c}) already has a ${here}.`, "warn");
    else toast("A robot is on or entering that cell.", "warn");
    return;
  }
  log(applyCell(r, c, tool));
  scene.clearExplored();
  overlay = null;
  refreshLayoutUi();
  handleHover([r, c]);
  layoutChanged();
}

// Change one cell (already checked with canPlace) and return a log line.
function applyCell(r, c, tool) {
  const here = occupant(r, c);
  let changed = "";

  if (tool === "erase" || (tool === here && tool !== "robot") || (tool === "robot" && here === "robot")) {
    if (here === "shelf" || here === "obstacle") {
      state.cells.delete(key(r, c));
      scene.setCell(r, c, null);
    } else if (here === "pickup") {
      const p = state.pickups.find((p) => p.r === r && p.c === c);
      state.pickups = state.pickups.filter((x) => x !== p);
      scene.removePickup(p.id);
    } else if (here === "robot") {
      state.homes = state.homes.filter(([hr, hc]) => !(hr === r && hc === c));
      scene.setRobots(state.homes);
      clearPlan();
    }
    changed = `Removed ${here} at (${r}, ${c})`;
  } else if (tool === "shelf" || tool === "obstacle") {
    const spec = { type: tool, variant: tool === "obstacle" ? state.variant : undefined };
    state.cells.set(key(r, c), spec);
    scene.setCell(r, c, { ...spec, animate: true });
    changed = `Placed ${tool === "obstacle" ? state.variant + " obstacle" : "shelf"} at (${r}, ${c})`;
  } else if (tool === "pickup") {
    let id;
    do id = "P" + state.nextPickup++; while (state.pickups.some((p) => p.id === id));
    state.pickups.push({ id, r, c });
    scene.setPickup(id, r, c, true);
    changed = `Added pickup ${id} at (${r}, ${c})`;
  } else if (tool === "robot") {
    state.homes.push([r, c]);
    scene.setRobots(state.homes);
    clearPlan();
    changed = `Added robot R${state.homes.length} at (${r}, ${c})`;
  }
  return changed;
}

let replanTimer = null;
function layoutChanged() {
  if (!sim.plan) return;
  if (midRun()) {
    if (sim.playing) {
      sim.replanPending = true;
    } else {
      sim.time = Math.floor(sim.time);
      applyPoses();
      replanFromCurrent();
    }
  } else {
    clearTimeout(replanTimer);
    replanTimer = setTimeout(() => planRoutes(), 180);
  }
}

// ---------- planning ----------
function clearPlan() {
  stopPlayback();
  sim.plan = null;
  sim.routes = [];
  sim.owners = new Map();
  sim.collectTicks = [];
  sim.collected = new Set();
  sim.carried = [];
  sim.time = 0;
  sim.makespan = 0;
  sim.tickOffset = 0;
  sim.replanPending = false;
  sim.replanned = false;
  sim.lastTick = -1;
  scene.setRoutes([]);
  scene.restorePickups();
  for (const p of state.pickups) scene.setPickupOwner(p.id, null);
  state.homes.forEach(([r, c], i) => {
    scene.setRobotPose(i, r, c);
    scene.snapRobotYaw(i, 0);
  });
  renderRunPanel();
  updateTimeline();
  setStatus("Ready", "");
}

async function planRoutes({ play = false } = {}) {
  if (sim.busy) return;
  if (!state.pickups.length) {
    toast("Add at least one pickup with the Pickup tool.", "warn");
    return;
  }
  clearPlan();
  sim.busy = true;
  $("planBtn").disabled = true;
  setStatus("Planning…", "busy");
  setLoading("Planning routes…");
  try {
    const plan = await api("/api/plan", { layout: layoutPayload(), algorithm: state.algorithm, optimize: state.optimize });
    installPlan(plan, false);
    log(`Planned with ${plan.method} using ${ALGO_NAMES[state.algorithm]}: ${plan.distance} steps, finishes at tick ${plan.makespan}, ${fmt(plan.duration_ms, 1)} ms`, "ok");
    if (play) startPlayback();
  } catch (error) {
    setStatus("Planning failed", "error");
    toast(error.message, "error");
    log("Planning failed: " + error.message, "error");
  } finally {
    sim.busy = false;
    $("planBtn").disabled = false;
    setLoading(null);
  }
}

async function replanFromCurrent() {
  if (sim.busy) return;
  const wasPlaying = sim.playing;
  sim.playing = false;
  sim.replanPending = false;
  const k = Math.floor(sim.time);
  const positions = sim.routes.map((route) => route[Math.min(k, route.length - 1)]);
  sim.busy = true;
  setStatus("Replanning…", "busy");
  setLoading("Layout changed, replanning…");
  try {
    const plan = await api("/api/plan", {
      layout: layoutPayload(positions),
      algorithm: state.algorithm,
      optimize: state.optimize,
    });
    for (const id of sim.collected) sim.carried.push({ id, robot: sim.owners.get(id) });
    sim.tickOffset += k;
    installPlan(plan, true);
    log(`Replanned from current positions: ${plan.distance} more steps, ${plan.makespan} more ticks`, "warn");
    toast("Layout changed, routes replanned.", "ok");
    if (wasPlaying) startPlayback();
  } catch (error) {
    setStatus("Blocked", "error");
    toast(error.message + " Remove the blocking object to continue.", "error");
    log("Replanning failed: " + error.message, "error");
    sim.replanFailed = true;
  } finally {
    sim.busy = false;
    setLoading(null);
  }
}

function installPlan(plan, keepProgress) {
  sim.plan = plan;
  sim.replanFailed = false;
  sim.routes = plan.robots.map((robot) => robot.route);
  sim.makespan = Math.max(...sim.routes.map((route) => route.length - 1));
  sim.time = 0;
  sim.lastTick = -1;
  sim.collected = new Set();
  sim.replanned = keepProgress;
  if (!keepProgress) {
    sim.carried = [];
    sim.tickOffset = 0;
  }

  sim.owners = new Map();
  for (const id of sim.carried.map((c) => c.id)) sim.owners.set(id, sim.carried.find((c) => c.id === id).robot);
  plan.robots.forEach((robot, index) => robot.pickups.forEach((id) => sim.owners.set(id, index)));
  for (const p of state.pickups) scene.setPickupOwner(p.id, sim.owners.has(p.id) ? sim.owners.get(p.id) : null);

  // When does each robot reach each of its pickups?
  sim.collectTicks = [];
  plan.robots.forEach((robot, index) => {
    const pending = new Set(robot.pickups);
    robot.route.forEach(([r, c], tick) => {
      for (const p of state.pickups) {
        if (pending.has(p.id) && p.r === r && p.c === c) {
          pending.delete(p.id);
          sim.collectTicks.push({ id: p.id, robot: index, tick });
        }
      }
    });
  });

  syncPickupsToTime(false);
  applyPoses(true);
  setStatus(keepProgress ? "Replanned" : "Route planned", "planned");
  renderRunPanel();
  updateTimeline();
}

// ---------- playback ----------
function startPlayback() {
  if (!sim.plan) {
    planRoutes({ play: true });
    return;
  }
  if (sim.replanFailed) {
    toast("The route is blocked. Remove the obstacle or plan again.", "warn");
    return;
  }
  if (sim.time >= sim.makespan) {
    resetPlayback(true);
    return;
  }
  sim.playing = true;
  setStatus("Running", "running");
  updatePlayButton();
}

function stopPlayback() {
  sim.playing = false;
  sim.stepTarget = null;
  updatePlayButton();
}

function resetPlayback(play = false) {
  if (!sim.plan && !sim.replanned) return;
  if (sim.replanned || sim.replanFailed) {
    planRoutes({ play });
    return;
  }
  stopPlayback();
  sim.time = 0;
  sim.lastTick = -1;
  syncPickupsToTime(false);
  applyPoses(true);
  setStatus("Route planned", "planned");
  renderRunPanel();
  updateTimeline();
  if (play) startPlayback();
}

function step() {
  if (!sim.plan) {
    toast("Plan routes first.", "warn");
    return;
  }
  if (sim.time >= sim.makespan) return;
  sim.stepTarget = Math.floor(sim.time) + 1;
  sim.playing = true;
  setStatus("Stepping", "running");
  updatePlayButton();
}

function updatePlayButton() {
  $("playBtn").classList.toggle("playing", sim.playing && sim.stepTarget === null);
  $("playLabel").textContent = sim.playing && sim.stepTarget === null ? "Pause" : "Play";
}

function poseAt(route, t) {
  const k = Math.floor(t);
  const f = t - k;
  const a = route[Math.min(k, route.length - 1)];
  const b = route[Math.min(k + 1, route.length - 1)];
  const moving = a[0] !== b[0] || a[1] !== b[1];
  return {
    r: a[0] + (b[0] - a[0]) * f,
    c: a[1] + (b[1] - a[1]) * f,
    heading: moving ? Math.atan2(b[1] - a[1], b[0] - a[0]) : null,
  };
}

function applyPoses(snap = false) {
  sim.routes.forEach((route, i) => {
    const pose = poseAt(route, sim.time);
    let heading = pose.heading;
    if (heading === null && snap) {
      // Face the first move of the route.
      for (let k = Math.floor(sim.time); k < route.length - 1; k++) {
        const [a, b] = [route[k], route[k + 1]];
        if (a[0] !== b[0] || a[1] !== b[1]) {
          heading = Math.atan2(b[1] - a[1], b[0] - a[0]);
          break;
        }
      }
    }
    scene.setRobotPose(i, pose.r, pose.c, heading);
    if (snap && heading !== null) scene.snapRobotYaw(i, heading);
  });
  const tick = Math.floor(sim.time);
  if (tick !== sim.lastTick) {
    sim.lastTick = tick;
    scene.setRoutes(sim.routes.map((route) => route.slice(Math.min(tick, route.length - 1))));
    renderProgress();
  }
}

// Make collected pickups match sim.time (used for scrubbing and resets).
function syncPickupsToTime(animate) {
  if (!animate) {
    scene.restorePickups();
    for (const c of sim.carried) scene.collectPickup(c.id, c.robot, true);
    sim.collected = new Set();
  }
  for (const entry of sim.collectTicks) {
    if (entry.tick <= sim.time + 1e-9 && !sim.collected.has(entry.id)) {
      sim.collected.add(entry.id);
      scene.collectPickup(entry.id, entry.robot, !animate);
      if (animate) log(`R${entry.robot + 1} picked up ${entry.id} at tick ${sim.tickOffset + entry.tick}`);
    }
  }
}

scene.onFrame((dt) => {
  if (!sim.playing || sim.busy) return;
  let next = sim.time + dt * sim.speed;
  if (sim.stepTarget !== null && next >= sim.stepTarget) next = sim.stepTarget;

  // Replan at the next whole tick so robots are centred on a cell.
  if (sim.replanPending && Math.floor(next) > Math.floor(sim.time)) {
    sim.time = Math.floor(next);
    applyPoses();
    syncPickupsToTime(true);
    replanFromCurrent();
    return;
  }

  sim.time = Math.min(next, sim.makespan);
  applyPoses();
  syncPickupsToTime(true);
  updateTimeline();

  if (sim.stepTarget !== null && sim.time >= sim.stepTarget) {
    sim.stepTarget = null;
    sim.playing = false;
    updatePlayButton();
    setStatus("Paused", "planned");
  }
  if (sim.time >= sim.makespan) {
    sim.playing = false;
    sim.stepTarget = null;
    updatePlayButton();
    const total = sim.tickOffset + sim.makespan;
    setStatus("Job complete", "done");
    toast(`All pickups collected. Robots home at tick ${total}.`, "ok");
    log(`Job complete at tick ${total}`, "ok");
  }
});

function updateTimeline() {
  const timeline = $("timeline");
  timeline.disabled = !sim.plan;
  timeline.max = String(sim.makespan || 0);
  timeline.value = String(sim.time);
  const total = state.pickups.length;
  const done = sim.carried.length + sim.collected.size;
  $("tickText").textContent = `Tick ${sim.tickOffset + Math.floor(sim.time)} / ${sim.tickOffset + sim.makespan}`;
  $("collectedText").textContent = `${done} / ${total} collected`;
}

// ---------- panels ----------
function renderRunPanel() {
  const plan = sim.plan;
  $("mDistance").textContent = plan ? plan.distance : "–";
  $("mMakespan").textContent = plan ? plan.makespan : "–";
  $("mTime").textContent = plan ? fmt(plan.duration_ms, 1) + " ms" : "–";
  $("mGain").textContent = plan && state.optimize ? fmt(plan.improvement_percent, 1) + "%" : "–";
  $("mMethod").textContent = plan
    ? `${plan.method} · shortest paths by ${ALGO_NAMES[state.algorithm]}` + (sim.replanned ? " · replanned mid-run" : "")
    : "Plan a route to see results.";

  const cards = $("robotCards");
  const routeText = $("routeText");
  if (!plan) {
    cards.innerHTML = '<p class="empty">No plan yet.</p>';
    routeText.innerHTML = '<p class="empty">The planned path is printed here.</p>';
    return;
  }
  cards.innerHTML = "";
  routeText.innerHTML = "";
  plan.robots.forEach((robot, i) => {
    const card = document.createElement("div");
    card.className = "robot-card";
    card.style.setProperty("--robot", ROBOT_COLORS[i]);
    const waits = robot.finish_tick - robot.steps;
    card.innerHTML = `
      <header><b>Robot R${i + 1}</b><span class="stat">${robot.steps} steps · ${waits} waits · home at tick ${robot.finish_tick}</span></header>
      <div class="progress"><i data-progress="${i}"></i></div>
      <div class="items">${robot.pickups.map((id) => `<span class="item" data-item="${id}">${id}</span>`).join("") || '<span class="stat">No pickups assigned</span>'}</div>`;
    cards.append(card);

    const p = document.createElement("p");
    p.style.setProperty("--robot", ROBOT_COLORS[i]);
    const parts = [];
    robot.route.forEach(([r, c], k) => {
      const prev = robot.route[k - 1];
      if (prev && prev[0] === r && prev[1] === c) parts[parts.length - 1] += " ⏸";
      else parts.push(`(${r},${c})`);
    });
    p.innerHTML = `<b>R${i + 1}</b> ${parts.join(" → ")}`;
    routeText.append(p);
  });
  renderProgress();
}

function renderProgress() {
  if (!sim.plan) return;
  sim.plan.robots.forEach((robot, i) => {
    const bar = document.querySelector(`[data-progress="${i}"]`);
    if (bar) bar.style.width = Math.min(100, (sim.time / Math.max(1, robot.finish_tick)) * 100) + "%";
  });
  for (const el of document.querySelectorAll("[data-item]")) {
    el.classList.toggle("done", sim.collected.has(el.dataset.item));
  }
  updateTimeline();
}

// ---------- search tab ----------
const EXPLAIN = {
  bfs: "BFS expands cells layer by layer with a FIFO queue. Every move costs 1, so the first time it reaches the goal it has a shortest path.",
  dijkstra: "Dijkstra pops the cell with the lowest path cost from a binary min-heap. On this unit-cost grid it explores the same cells as BFS, plus heap overhead.",
  astar: "A* ranks cells by f = g + h, where h is the Manhattan distance to the goal. It searches toward the goal and skips most of the grid while still finding a shortest path.",
};
let searchAlgo = "astar";
let searchAnim = null;

function searchEndpoints(selectId) {
  const value = $(selectId).value;
  const start = sim.plan && sim.routes[0] ? sim.routes[0][Math.min(Math.floor(sim.time), sim.routes[0].length - 1)] : state.homes[0];
  if (value === "__corner") return { start, goal: [state.rows - 1, state.cols - 1] };
  const pickup = state.pickups.find((p) => p.id === value);
  return pickup ? { start, goal: [pickup.r, pickup.c] } : null;
}

async function runSearch() {
  const ends = searchEndpoints("searchGoal");
  if (!ends) return toast("Add a pickup to search for.", "warn");
  try {
    setLoading("Searching…");
    const result = await api("/api/search", { layout: layoutPayload(), algorithm: searchAlgo, ...ends });
    scene.clearExplored();
    overlay = { cells: result.explored, count: 0, color: ALGO_COLORS[searchAlgo], path: null, goal: ends.goal };
    $("sExplored").textContent = result.explored.length;
    $("sDistance").textContent = result.distance ?? "None";
    $("sTime").textContent = fmt(result.time_ms, 2) + " ms";
    const path = result.path
      ? `<div class="route-text">${result.path.map(([r, c]) => `(${r},${c})`).join(" → ")}</div>`
      : "<p>No path: the goal is unreachable.</p>";
    $("searchExplain").innerHTML = `<p>${EXPLAIN[searchAlgo]}</p>${path}`;
    log(`${ALGO_NAMES[searchAlgo]} search (${ends.start}) → (${ends.goal}): explored ${result.explored.length} cells, distance ${result.distance ?? "none"}`);
    const duration = Math.min(4, Math.max(0.8, result.explored.length * 0.012));
    searchAnim = { cells: result.explored, path: result.path, t: 0, duration };
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setLoading(null);
  }
}

scene.onFrame((dt) => {
  if (!searchAnim) return;
  searchAnim.t += dt;
  const progress = Math.min(1, searchAnim.t / searchAnim.duration);
  const count = Math.ceil(searchAnim.cells.length * progress);
  scene.setExplored(searchAnim.cells, count, overlay.color);
  overlay.count = count;
  if (progress >= 1) {
    if (searchAnim.path) scene.showSearchPath(searchAnim.path);
    overlay.path = searchAnim.path;
    searchAnim = null;
  }
});

// ---------- compare tab ----------
function chartCard(title, legend = "") {
  const card = document.createElement("div");
  card.className = "chart-card";
  card.innerHTML = `<h4>${title}</h4>${legend}<canvas class="chart"></canvas>`;
  return card;
}

let compareMode = "algorithms";
const comparison = new ComparisonView({
  root: $("compareView"),
  panels: $("comparePanels"),
  title: $("compareTitle"),
  subtitle: $("compareSubtitle"),
  replay: $("compareReplay"),
  close: $("compareClose"),
  onClose: () => applyView(),
});

// The full layout (all pickups, robots at home), ignoring playback progress.
function staticLayout(homes = state.homes) {
  const layout = layoutPayload();
  layout.pickups = state.pickups.map((p) => ({ ...p }));
  layout.homes = homes;
  return layout;
}

function staticModel(homes = state.homes) {
  return {
    rows: state.rows,
    cols: state.cols,
    cells: state.cells,
    pickups: state.pickups.map((p) => ({ ...p })),
    homes,
    robotColors: ROBOT_COLORS,
  };
}

// Robot homes for an n-robot fleet: the current homes first, then free corners.
function fleetHomes(n) {
  const homes = state.homes.slice(0, n).map((h) => [...h]);
  const R = state.rows - 1, C = state.cols - 1;
  const candidates = [[R, C], [0, C], [R, 0], [0, 0], [0, Math.floor(C / 2)], [R, Math.floor(C / 2)], [Math.floor(R / 2), 0], [Math.floor(R / 2), C]];
  for (const [r, c] of candidates) {
    if (homes.length >= n) break;
    if (occupant(r, c) === null && !homes.some(([hr, hc]) => hr === r && hc === c)) homes.push([r, c]);
  }
  return homes.length === n ? homes : null;
}

async function runComparison() {
  if (!state.pickups.length) return toast("Add at least one pickup first.", "warn");
  stopPlayback();
  setLoading("Preparing comparison…");
  $("compareBtn").disabled = true;
  try {
    if (compareMode === "algorithms") await compareAlgorithms();
    else if (compareMode === "tour") await compareTours();
    else await compareFleets();
    applyView();
  } catch (error) {
    toast(error.message, "error");
    log("Comparison failed: " + error.message, "error");
  } finally {
    $("compareBtn").disabled = false;
    setLoading(null);
  }
}

async function compareAlgorithms() {
  const algos = [...$("cmpAlgos").querySelectorAll(".chip.active")].map((b) => b.dataset.algo);
  if (algos.length < 2) throw new Error("Pick at least two algorithms.");
  const ends = searchEndpoints("compareGoal");
  if (!ends) throw new Error("Choose a goal.");
  const layout = staticLayout();
  const [results, timing] = await Promise.all([
    Promise.all(algos.map((algorithm) => api("/api/search", { layout, algorithm, ...ends }))),
    api("/api/compare", { layout, ...ends }),
  ]);
  const times = {};
  for (const row of timing.searches) times[row.algorithm] = row.time_ms;
  const title = algos.map((a) => ALGO_NAMES[a]).join(" vs ");
  comparison.open("algorithms", title, `R1 (${ends.start.join(", ")}) to (${ends.goal.join(", ")})`,
    searchPanels(results, times, ends.start, ends.goal), staticModel());

  const fewest = Math.min(...results.map((r) => r.explored.length));
  renderTable(["Algorithm", "Explored", "Path", "Avg. ms"], results.map((r) => ({
    best: r.explored.length === fewest,
    cells: [ALGO_NAMES[r.algorithm], r.explored.length, r.distance ?? "–", fmt(times[r.algorithm], 3)],
  })));
  const chart = chartCard("Cells explored");
  $("compareResults").append(chart);
  barChart(chart.querySelector("canvas"), results.map((r) => ({ label: ALGO_NAMES[r.algorithm], value: r.explored.length, color: ALGO_COLORS[r.algorithm] })));
  log(`Compared ${title} from (${ends.start}) to (${ends.goal})`);
}

async function compareTours() {
  const homes = [state.homes[0]];
  const layout = staticLayout(homes);
  const [plain, improved] = await Promise.all([false, true].map((optimize) =>
    api("/api/plan", { layout, algorithm: state.algorithm, optimize })));
  const pickups = layout.pickups;
  const panels = [
    { ...drivePanel("Nearest Neighbor", COLORS.faint, plain, homes, pickups, "Shorter tour"), score: plain.distance },
    { ...drivePanel("Nearest Neighbor + 2-opt", COLORS.brand, improved, homes, pickups, "Shorter tour"), score: improved.distance },
  ];
  for (const p of panels) {
    p.stats = [["Total steps", String(p.plan.distance)], ["Finish tick", String(p.plan.makespan)], ["Plan time", fmt(p.plan.duration_ms, 1) + " ms"]];
  }
  comparison.open("tour", "Nearest Neighbor vs 2-opt", `Robot R1, ${pickups.length} pickups, shortest paths by ${ALGO_NAMES[state.algorithm]}`,
    panels, staticModel(homes));
  renderTable(["Tour", "Steps", "Plan ms"], panels.map((p) => ({
    best: p.score === Math.min(...panels.map((x) => x.score)),
    cells: [p.name, p.plan.distance, fmt(p.plan.duration_ms, 1)],
  })));
  log(`Compared tours: ${plain.distance} vs ${improved.distance} steps`);
}

async function compareFleets() {
  const sizes = [1, 2, 3];
  const homeSets = sizes.map(fleetHomes);
  if (homeSets.some((h) => !h)) throw new Error("Not enough free cells for robot homes.");
  const plans = await Promise.all(homeSets.map((homes) =>
    api("/api/plan", { layout: staticLayout(homes), algorithm: state.algorithm, optimize: state.optimize })));
  const panels = plans.map((plan, i) => {
    const panel = drivePanel(`${sizes[i]} robot${sizes[i] > 1 ? "s" : ""}`, ROBOT_COLORS[i], plan, homeSets[i], state.pickups, "Finishes first");
    panel.score = plan.makespan;
    panel.stats = [["Finish tick", String(plan.makespan)], ["Total steps", String(plan.distance)], ["Plan time", fmt(plan.duration_ms, 1) + " ms"]];
    return panel;
  });
  comparison.open("fleet", "1 vs 2 vs 3 robots", `${state.pickups.length} pickups, same layout`, panels, staticModel());
  renderTable(["Fleet", "Finish tick", "Steps"], panels.map((p) => ({
    best: p.score === Math.min(...panels.map((x) => x.score)),
    cells: [p.name, p.plan.makespan, p.plan.distance],
  })));
  log(`Compared fleets: finish ticks ${plans.map((p) => p.makespan).join(" / ")}`);
}

function renderTable(headers, rows) {
  const out = $("compareResults");
  out.innerHTML = "";
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML = `<thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>` +
    rows.map((row) => `<tr class="${row.best ? "best" : ""}">${row.cells.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("");
  out.append(table);
}

// ---------- views ----------
function applyView() {
  const comparing = comparison.isOpen;
  $("view3d").hidden = view === "map";
  $("view2d").hidden = view !== "map";
  $("minimapBox").hidden = view === "map" || comparing;
  scene.paused = view === "map" || comparing;
  if (!comparing) scene.setCursor(null);
}

// Camera follows robot `index` from above, in 3D and in the 2D map.
function setFollow(index) {
  follow = index;
  for (const b of $("followModes").querySelectorAll("button")) {
    b.classList.toggle("active", b.dataset.follow === (index == null ? "off" : String(index)));
  }
  if (comparison.isOpen) comparison.close();
  scene.setFollow(index);
  if (index != null) log(`Camera following R${index + 1}. Scroll to zoom in or out.`);
}

function syncFollowButtons() {
  const count = state.homes.length;
  for (const b of $("followModes").querySelectorAll("button")) {
    if (b.dataset.follow !== "off") b.disabled = Number(b.dataset.follow) >= count;
  }
  if (follow != null && follow >= count) setFollow(null);
}

function setView(next) {
  view = next;
  for (const b of $("viewModes").querySelectorAll("button")) b.classList.toggle("active", b.dataset.view === next);
  if (comparison.isOpen) comparison.close();
  if (next !== "map") scene.setView(next);
  applyView();
}

function mapModel() {
  const done = new Set(sim.carried.map((c) => c.id));
  for (const id of sim.collected) done.add(id);
  let robots;
  let routes = [];
  if (sim.plan) {
    const k = Math.floor(sim.time);
    robots = sim.routes.map((route, i) => ({ ...poseAt(route, sim.time), color: ROBOT_COLORS[i], label: "R" + (i + 1) }));
    routes = sim.routes.map((route, i) => ({ cells: route.slice(Math.min(k, route.length - 1)), color: ROBOT_COLORS[i] }));
    robots.forEach((robot, i) => { if (robot.heading == null) robot.heading = lastHeading[i] ?? null; else lastHeading[i] = robot.heading; });
    for (const id of done) {
      const owner = sim.owners.get(id);
      if (owner != null && robots[owner]) robots[owner].cargo = (robots[owner].cargo || 0) + 1;
    }
  } else {
    robots = state.homes.map(([r, c], i) => ({ r, c, heading: null, color: ROBOT_COLORS[i], label: "R" + (i + 1) }));
  }
  return {
    rows: state.rows,
    cols: state.cols,
    cells: state.cells,
    homes: state.homes,
    robotColors: ROBOT_COLORS,
    pickups: state.pickups.map((p) => ({
      ...p,
      done: done.has(p.id),
      ownerColor: sim.owners.has(p.id) ? ROBOT_COLORS[sim.owners.get(p.id)] : null,
    })),
    robots,
    routes,
    explored: overlay,
    path: overlay?.path ? { cells: overlay.path, color: COLORS.path } : null,
    goal: overlay?.goal,
    hover,
    followed: follow,
    focus: follow != null && robots[follow] ? { r: robots[follow].r, c: robots[follow].c, span: follow2dSpan, color: robots[follow].color } : null,
  };
}
const lastHeading = [];

let minimapClock = 0;
let followCount = -1;
scene.onFrame((dt) => {
  if (comparison.isOpen) return;
  if (state.homes.length !== followCount) {
    followCount = state.homes.length;
    syncFollowButtons();
  }
  if (view === "map") {
    map2d.draw(mapModel());
  } else {
    minimapClock += dt;
    if (minimapClock > 1 / 15) {
      minimapClock = 0;
      minimap.draw({ ...mapModel(), hover: null, focus: null, followed: follow });
    }
  }
});

// ---------- benchmark tab ----------
async function runBenchmark() {
  $("benchBtn").disabled = true;
  setLoading("Running benchmark (this takes a few seconds)…");
  try {
    const records = await api("/api/benchmark", {
      repetitions: Number($("benchReps").value),
      scenarios: ["small", "medium", "large", "extended"],
    });
    const out = $("benchResults");
    out.innerHTML = "";
    const legend = '<div class="chart-legend">' + Object.keys(ALGO_NAMES).map((a) => `<span><i style="background:${ALGO_COLORS[a]}"></i>${ALGO_NAMES[a]}</span>`).join("") + "</div>";
    const timeCard = chartCard("Time vs. grid size", legend);
    const nodeCard = chartCard("Explored cells vs. grid size", legend);
    out.append(timeCard, nodeCard);
    const series = (field) => Object.keys(ALGO_NAMES).map((a) => ({
      label: ALGO_NAMES[a],
      color: ALGO_COLORS[a],
      points: records.filter((r) => r.algorithm === a).map((r) => [r.rows * r.columns, r[field]]),
    }));
    lineChart(timeCard.querySelector("canvas"), series("execution_time_ms"), { xLabel: "cells (V)", yLabel: "ms" });
    lineChart(nodeCard.querySelector("canvas"), series("explored_nodes"), { xLabel: "cells (V)", yLabel: "explored" });

    const table = document.createElement("table");
    table.className = "table";
    const tours = records.filter((r) => r.algorithm.startsWith("nearest"));
    const grids = [...new Set(tours.map((r) => r.rows))];
    table.innerHTML = "<thead><tr><th>Grid</th><th>NN steps</th><th>2-opt steps</th><th>Gain</th></tr></thead>" +
      grids.map((rows) => {
        const nn = tours.find((r) => r.rows === rows && !r.algorithm.includes("2opt"));
        const opt = tours.find((r) => r.rows === rows && r.algorithm.includes("2opt"));
        return `<tr><td>${rows} × ${rows}</td><td>${nn?.distance ?? "–"}</td><td>${opt?.distance ?? "–"}</td><td>${fmt(opt?.improvement_percent, 1)}%</td></tr>`;
      }).join("");
    out.append(table);
    log(`Benchmark finished: ${records.length} measurements saved`, "ok");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    $("benchBtn").disabled = false;
    setLoading(null);
  }
}

// ---------- saved layouts ----------
async function refreshSaved() {
  try {
    const names = await api("/api/layouts");
    const select = $("savedLayouts");
    select.innerHTML = "";
    if (!names.length) select.add(new Option("No saved layouts", ""));
    for (const name of names) select.add(new Option(name, name));
  } catch {
    /* Saved layouts are optional. */
  }
}

async function saveLayout() {
  const name = $("layoutName").value.trim();
  if (!name) return toast("Enter a name for the layout.", "warn");
  try {
    await api("/api/layouts", { name, layout: layoutPayload() });
    toast(`Saved layout “${name}”.`, "ok");
    log(`Saved layout ${name}`);
    refreshSaved();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function loadSaved() {
  const name = $("savedLayouts").value;
  if (!name) return;
  try {
    const data = await api("/api/layouts/" + encodeURIComponent(name));
    loadLayout({
      rows: data.rows,
      cols: data.cols,
      cells: [...data.shelves.map(([r, c]) => [r, c, "shelf"]), ...data.obstacles.map(([r, c]) => [r, c, "obstacle"])],
      pickups: data.pickups,
      homes: data.homes,
    });
    log(`Loaded layout ${name}`);
  } catch (error) {
    toast(error.message, "error");
  }
}

// ---------- wiring ----------
function generate() {
  const preset = $("presetSelect").value;
  const size = Number($("gridSize").value);
  const layout = buildPreset(preset, size);
  loadLayout(layout);
  log(`Generated ${$("presetSelect").selectedOptions[0].text} (${layout.rows} × ${layout.cols})`);
}

$("generateBtn").addEventListener("click", generate);
$("presetSelect").addEventListener("change", generate);
$("gridSize").addEventListener("change", () => {
  if ($("presetSelect").value === "demo") $("presetSelect").value = "aisles";
  generate();
});

$("tools").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button) selectTool(button.dataset.tool);
});
function selectTool(tool) {
  state.tool = tool;
  for (const b of $("tools").querySelectorAll("button")) b.classList.toggle("active", b.dataset.tool === tool);
  $("obstacleVariants").hidden = tool !== "obstacle";
  if (scene.hoverCell) handleHover(scene.hoverCell);
}
$("obstacleVariants").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  state.variant = button.dataset.variant;
  for (const b of $("obstacleVariants").querySelectorAll("button")) b.classList.toggle("active", b === button);
});

segmented("algorithms", "algo", (algo) => {
  state.algorithm = algo;
  if (sim.plan && !midRun()) planRoutes();
});
segmented("searchAlgos", "algo", (algo) => { searchAlgo = algo; });
$("viewModes").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button) setView(button.dataset.view);
});
$("followModes").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button && !button.disabled) setFollow(button.dataset.follow === "off" ? null : Number(button.dataset.follow));
});
segmented("compareModes", "mode", (mode) => {
  compareMode = mode;
  $("cmpAlgoOptions").hidden = mode !== "algorithms";
  const note = $("cmpModeNote");
  note.hidden = mode === "algorithms";
  note.textContent = mode === "tour"
    ? "Robot R1's tour built by Nearest Neighbor alone, next to the same tour improved with 2-opt. Larger layouts show a bigger difference."
    : "The same pickups planned for 1, 2 and 3 robots. Extra robots start in free corners if needed.";
});
$("cmpAlgos").addEventListener("click", (event) => {
  const chip = event.target.closest(".chip");
  if (!chip) return;
  const active = $("cmpAlgos").querySelectorAll(".chip.active");
  if (chip.classList.contains("active") && active.length <= 2) return toast("Keep at least two algorithms selected.", "warn");
  chip.classList.toggle("active");
});
$("optimizeToggle").addEventListener("change", (event) => {
  state.optimize = event.target.checked;
  if (sim.plan && !midRun()) planRoutes();
});

$("planBtn").addEventListener("click", () => planRoutes());
$("playBtn").addEventListener("click", () => (sim.playing && sim.stepTarget === null ? (stopPlayback(), setStatus("Paused", "planned")) : startPlayback()));
$("stepBtn").addEventListener("click", step);
$("resetBtn").addEventListener("click", () => resetPlayback(false));
$("speed").addEventListener("input", (event) => {
  sim.speed = Number(event.target.value);
  $("speedValue").textContent = sim.speed + " tiles/s";
});
$("speedValue").textContent = sim.speed + " tiles/s";
$("timeline").addEventListener("input", (event) => {
  if (!sim.plan || sim.busy) return;
  stopPlayback();
  sim.time = Number(event.target.value);
  syncPickupsToTime(false);
  applyPoses();
  renderProgress();
  setStatus("Paused", "planned");
});

$("tabs").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  for (const b of $("tabs").querySelectorAll("button")) b.classList.toggle("active", b === button);
  for (const panel of document.querySelectorAll("[data-panel]")) panel.hidden = panel.dataset.panel !== button.dataset.tab;
  if (button.dataset.tab === "ai") assistant.open();
});
$("searchBtn").addEventListener("click", runSearch);
$("clearSearchBtn").addEventListener("click", () => {
  searchAnim = null;
  overlay = null;
  scene.clearExplored();
});
$("compareBtn").addEventListener("click", runComparison);
$("benchBtn").addEventListener("click", runBenchmark);
$("saveLayoutBtn").addEventListener("click", saveLayout);
$("loadLayoutBtn").addEventListener("click", loadSaved);
$("helpBtn").addEventListener("click", () => $("helpDialog").showModal());

const VIEWS = ["orbit", "map"];
document.addEventListener("keydown", (event) => {
  if (event.target.closest("input, select, textarea") || event.ctrlKey || event.metaKey || event.altKey) return;
  const k = event.key.toLowerCase();
  if (k === " ") {
    event.preventDefault();
    $("playBtn").click();
  } else if (k === "s") step();
  else if (k === "r") resetPlayback(false);
  else if (k === "p") planRoutes();
  else if ("12345".includes(k) && k.length === 1) selectTool(["shelf", "obstacle", "pickup", "robot", "erase"][Number(k) - 1]);
  else if (k === "v") setView(VIEWS[(VIEWS.indexOf(view) + 1) % VIEWS.length]);
  else if (k === "f") {
    // Off -> R1 -> R2 -> ... -> Off
    const next = follow == null ? 0 : follow + 1;
    setFollow(next < state.homes.length ? next : null);
  }
  else if (k === "escape" && comparison.isOpen) comparison.close();
});

// ---------- AI assistant ----------
// Read-only summary of the live simulation, sent with every question.
function aiContext() {
  const plan = sim.plan;
  const done = new Set([...sim.carried.map((c) => c.id), ...sim.collected]);
  const obstacles = [];
  let shelves = 0;
  for (const [k, spec] of state.cells) {
    if (spec.type === "shelf") shelves++;
    else if (obstacles.length < 80) obstacles.push([...k.split(",").map(Number), spec.variant]);
  }
  return {
    layout: {
      rows: state.rows,
      cols: state.cols,
      shelf_cells: shelves,
      obstacles,
      pickups: state.pickups.map((p) => ({ id: p.id, row: p.r, col: p.c, collected: done.has(p.id) })),
      robots: state.homes.map(([r, c], i) => ({ id: "R" + (i + 1), home: [r, c] })),
      movement: "4-neighbor grid, each move costs one step",
    },
    settings: { pathfinder: state.algorithm, two_opt: state.optimize },
    plan: plan ? {
      method: plan.method,
      total_steps: plan.distance,
      finish_tick: plan.makespan,
      plan_time_ms: plan.duration_ms,
      two_opt_gain_percent: plan.improvement_percent ?? null,
      replanned_mid_run: sim.replanned,
      robots: plan.robots.map((robot, i) => ({ id: "R" + (i + 1), pickups: robot.pickups, steps: robot.route.length - 1, route_start: robot.route.slice(0, 12) })),
    } : null,
    playback: { tick: Math.floor(sim.time) + sim.tickOffset, playing: sim.playing },
    view: view,
  };
}

// Runs an action the assistant proposed, after the user clicked Apply.
// ---------- AI actions ----------
// Every action the assistant may take (see src/ai/actions.py). The server has
// already checked names, types and ranges; these handlers check the current
// state, use the same functions as the buttons, and return a short summary.
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitIdle() {
  clearTimeout(replanTimer);
  for (let i = 0; i < 100 && sim.busy; i++) await sleep(50);
}

function clickIn(containerId, selector) {
  const button = $(containerId).querySelector(selector);
  if (!button) throw new Error("That option is not available.");
  if (!button.classList.contains("active")) button.click();
}

function openTab(tab) {
  $("tabs").querySelector(`[data-tab="${tab}"]`)?.click();
}

function editCells(item, cells, variant) {
  if (variant && item === "obstacle") {
    state.variant = variant;
    for (const b of $("obstacleVariants").querySelectorAll("button")) b.classList.toggle("active", b.dataset.variant === variant);
  }
  let done = 0;
  const skipped = [];
  for (const [r, c] of cells) {
    if (r >= state.rows || c >= state.cols) { skipped.push(`(${r}, ${c}) is outside the grid`); continue; }
    const here = occupant(r, c);
    if (item === "erase") {
      if (!here) continue;
      if (!canPlace(r, c, "erase")) { skipped.push(`(${r}, ${c}) keeps the last robot`); continue; }
      applyCell(r, c, "erase");
      done++;
      continue;
    }
    if (here === item && item !== "obstacle") continue;
    if ((item === "shelf" || item === "obstacle") && (here === "shelf" || here === "obstacle")) {
      state.cells.delete(key(r, c)); // replace the block, keeping the cell blocked
    } else if (here === "pickup" && item === "pickup") {
      continue;
    } else if (!canPlace(r, c, item)) {
      skipped.push(item === "robot" && state.homes.length >= 3 ? "at most 3 robots" : `(${r}, ${c}) has a ${here || "robot nearby"}`);
      continue;
    }
    applyCell(r, c, item);
    done++;
  }
  if (done) {
    scene.clearExplored();
    overlay = null;
    refreshLayoutUi();
    layoutChanged();
  }
  if (!done && skipped.length) throw new Error("Nothing changed: " + skipped.slice(0, 3).join("; "));
  return `${item === "erase" ? "Cleared" : "Placed"} ${done} cell${done === 1 ? "" : "s"}` + (skipped.length ? ` (skipped ${skipped.length}: ${skipped.slice(0, 2).join("; ")})` : "");
}

function rectCells({ top, left, bottom, right }) {
  const cells = [];
  for (let r = top; r <= Math.min(bottom, state.rows - 1); r++) {
    for (let c = left; c <= Math.min(right, state.cols - 1); c++) cells.push([r, c]);
  }
  return cells;
}

function statusSummary() {
  const ctx = aiContext();
  const L = ctx.layout;
  const parts = [`${L.rows} × ${L.cols} grid, ${L.shelf_cells} shelves, ${L.obstacles.length} obstacles, ${L.pickups.length} pickups, ${L.robots.length} robots`,
    `pathfinder ${ALGO_NAMES[state.algorithm]}, 2-opt ${state.optimize ? "on" : "off"}`];
  if (ctx.plan) parts.push(`plan: ${ctx.plan.total_steps} steps, finishes at tick ${ctx.plan.finish_tick}, now at tick ${ctx.playback.tick}${sim.playing ? " (playing)" : ""}`);
  else parts.push("no plan yet");
  return parts.join("; ");
}

async function setPickers(a) {
  if (a.pathfinder && a.pathfinder !== state.algorithm) {
    state.algorithm = a.pathfinder;
    for (const b of $("algorithms").querySelectorAll("button")) b.classList.toggle("active", b.dataset.algo === a.pathfinder);
  }
  if (typeof a.optimize === "boolean" && a.optimize !== state.optimize) {
    state.optimize = a.optimize;
    $("optimizeToggle").checked = a.optimize;
  }
}

async function applyAiAction(action) {
  const a = action.arguments || {};
  switch (action.name) {
    case "get_status":
      return statusSummary();

    case "new_layout": {
      const size = a.size || state.rows;
      $("presetSelect").value = a.preset;
      $("gridSize").value = String([10, 15, 20, 25, 30, 40].includes(size) ? size : state.rows);
      const layout = buildPreset(a.preset, size);
      loadLayout(layout);
      log(`AI: generated ${$("presetSelect").selectedOptions[0].text} (${layout.rows} × ${layout.cols})`, "ok");
      return `New ${a.preset} layout, ${layout.rows} × ${layout.cols}`;
    }
    case "set_grid_size": {
      const preset = $("presetSelect").value === "demo" ? "aisles" : $("presetSelect").value;
      $("presetSelect").value = preset;
      const layout = buildPreset(preset, a.size);
      loadLayout(layout);
      log(`AI: grid set to ${a.size} × ${a.size}`, "ok");
      return `Grid is now ${layout.rows} × ${layout.cols} (${preset} layout)`;
    }
    case "place":
      await waitIdle();
      return editCells(a.item, a.cells, a.variant);
    case "erase":
      await waitIdle();
      return editCells("erase", a.cells);
    case "fill_rect":
      await waitIdle();
      return editCells(a.item, rectCells(a), a.variant);
    case "erase_rect": {
      await waitIdle();
      const cells = rectCells(a).filter(([r, c]) => occupant(r, c) && occupant(r, c) !== "robot");
      return cells.length ? editCells("erase", cells) : "The rectangle was already empty";
    }
    case "clear_layout": {
      await waitIdle();
      const cells = [...state.cells.keys()].map((k) => k.split(",").map(Number)).concat(state.pickups.map((p) => [p.r, p.c]));
      return cells.length ? editCells("erase", cells) : "The floor was already empty";
    }
    case "add_obstacle":
      await waitIdle();
      if (occupant(a.row, a.column)) throw new Error(`Cell (${a.row}, ${a.column}) already has a ${occupant(a.row, a.column)}.`);
      return editCells("obstacle", [[a.row, a.column]]);
    case "remove_obstacle": {
      await waitIdle();
      const here = occupant(a.row, a.column);
      if (here !== "obstacle" && here !== "shelf") throw new Error(`There is no obstacle at (${a.row}, ${a.column}).`);
      return editCells("erase", [[a.row, a.column]]);
    }

    case "set_algorithm":
      await setPickers({ pathfinder: a.pathfinder });
      if (sim.plan && !midRun()) { await waitIdle(); await planRoutes(); }
      return `Pathfinder set to ${ALGO_NAMES[a.pathfinder]}`;
    case "set_two_opt":
      await setPickers({ optimize: a.enabled });
      if (sim.plan && !midRun()) { await waitIdle(); await planRoutes(); }
      return `2-opt ${a.enabled ? "on" : "off"}`;
    case "plan_route": {
      if (!state.pickups.length) throw new Error("There are no pickups to collect. Place some first.");
      await setPickers(a);
      await waitIdle();
      await planRoutes({ play: !!a.play });
      if (!sim.plan) throw new Error("Planning failed; see the log.");
      return `Planned with ${ALGO_NAMES[state.algorithm]}${state.optimize ? " + 2-opt" : ""}: ${sim.plan.distance} steps, finishes at tick ${sim.plan.makespan}`;
    }
    case "playback":
      await waitIdle();
      if (a.command === "play") {
        if (!sim.plan && !state.pickups.length) throw new Error("Nothing to play: add pickups first.");
        startPlayback();
        return sim.plan ? "Playing" : "Planning, then playing";
      }
      if (!sim.plan) throw new Error("There is no plan yet.");
      if (a.command === "pause") { stopPlayback(); setStatus("Paused", "planned"); return "Paused"; }
      if (a.command === "step") { step(); return "Stepped one tick"; }
      resetPlayback(false);
      return "Back to the start";
    case "set_speed": {
      const value = Math.min(10, Math.max(0.5, Math.round(a.tiles_per_second * 2) / 2));
      $("speed").value = String(value);
      $("speed").dispatchEvent(new Event("input"));
      return `Speed ${value} tiles/s`;
    }
    case "set_view":
      setView(a.view === "2d" ? "map" : "orbit");
      return a.view === "2d" ? "Showing the 2D map" : "Showing the 3D view";
    case "follow_robot":
      if (a.robot === 0) { setFollow(null); return "Camera stopped following"; }
      if (a.robot > state.homes.length) throw new Error(`There are only ${state.homes.length} robots.`);
      setFollow(a.robot - 1);
      return `Following R${a.robot}`;
    case "open_tab":
      openTab(a.tab);
      return `Opened the ${a.tab} tab`;

    case "run_search": {
      clickIn("searchAlgos", `[data-algo="${a.algorithm}"]`);
      const goal = a.goal && a.goal.toLowerCase() !== "corner" ? a.goal.toUpperCase() : "__corner";
      if (goal !== "__corner" && !state.pickups.some((p) => p.id === goal)) throw new Error(`There is no pickup ${a.goal}.`);
      $("searchGoal").value = goal;
      openTab("search");
      await runSearch();
      return `${ALGO_NAMES[a.algorithm]} search to ${goal === "__corner" ? "the far corner" : goal}: explored ${$("sExplored").textContent} cells, distance ${$("sDistance").textContent}`;
    }
    case "compare": {
      if (!state.pickups.length) throw new Error("Add at least one pickup first.");
      openTab("compare");
      clickIn("compareModes", `[data-mode="${a.mode}"]`);
      if (a.algorithms) {
        for (const chip of $("cmpAlgos").querySelectorAll(".chip")) chip.classList.toggle("active", a.algorithms.includes(chip.dataset.algo));
      }
      if (a.goal) {
        const goal = a.goal.toLowerCase() === "corner" ? "__corner" : a.goal.toUpperCase();
        if ([...$("compareGoal").options].some((o) => o.value === goal)) $("compareGoal").value = goal;
      }
      await runComparison();
      if (!comparison.isOpen) throw new Error("The comparison could not run; see the log.");
      return `Comparing ${a.mode}`;
    }
    case "close_compare":
      if (comparison.isOpen) comparison.close();
      return "Comparison closed";
    case "run_benchmark":
      openTab("bench");
      await runBenchmark();
      return "Benchmark finished";
    case "save_layout":
      $("layoutName").value = a.name;
      await saveLayout();
      return `Saved layout “${a.name}”`;
    case "load_layout": {
      await refreshSaved();
      const option = [...$("savedLayouts").options].find((o) => o.value && o.value.toLowerCase() === a.name.toLowerCase());
      if (!option) throw new Error(`No saved layout called “${a.name}”.`);
      $("savedLayouts").value = option.value;
      await loadSaved();
      return `Loaded layout “${option.value}”`;
    }
    default:
      throw new Error("This page does not know the action " + action.name + ".");
  }
}

const assistant = initAssistant({ $, api, getContext: aiContext, applyAction: applyAiAction, log });

// ---------- start ----------
loadLayout(buildPreset("demo", 20));
scene.setView("orbit", true);
refreshSaved();
log("RouteWise ready. Click tiles to edit the warehouse, then plan routes.", "ok");

// Scroll the 2D map to zoom while following a robot.
$("view2d").addEventListener("wheel", (event) => {
  if (follow == null) return;
  event.preventDefault();
  follow2dSpan = Math.min(40, Math.max(5, follow2dSpan * (event.deltaY > 0 ? 1.12 : 0.89)));
}, { passive: false });
