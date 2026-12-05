// Compare tab: BFS | Dijkstra | A* | DFS | Bellman-Ford side by side, and tour strategies with a 2-opt replay.
import { api, toJson } from "./api.js";
import { barChart, PALETTE } from "./charts.js";
import { banner } from "./panels.js";
import { computeView, drawScene, prepCanvas } from "./renderer.js";
import { $, $$, S, sleep } from "./store.js";

const ALGOS = ["bfs", "dijkstra", "astar", "dfs", "bellman_ford"];
const NAMES = { bfs: "BFS", dijkstra: "Dijkstra", astar: "A*", dfs: "DFS", bellman_ford: "Bellman-Ford", fixed: "Fixed", nn: "NN", "2opt": "NN+2-opt", optimal: "Optimal" };
const TOUR_COLORS = { fixed: "#64748b", nn: "#d97706", "2opt": "#0d9488", optimal: "#16a34a" };
let cmp = null, tour = null, visible = new Set(["fixed", "2opt"]), animToken = 0, tourAnim = null;

function fillTargets() {
  const sel = $("#cmp-target"), L = S.L, prev = sel.value;
  sel.innerHTML = L.products.map((p) => `<option value="${p.cell}">product ${p.label}</option>`).join("") +
    `<option value="station:${L.station}">station</option>`;
  if ([...sel.options].some((o) => o.value === prev)) sel.value = prev;
  else if (L.products.length) sel.value = String(L.products[0].cell); // product A by default
}

function drawMini(upto = null) {
  if (!cmp) return;
  for (const a of ALGOS) {
    const r = cmp.results.find((x) => x.algorithm === a), cv = $(`canvas[data-cmp="${a}"]`);
    const view = computeView(cv, S.L);
    const done = upto == null || upto >= r.expansion_order.length;
    drawScene(cv, view, {
      L: S.L, heat: { order: r.expansion_order, upto: upto ?? r.expansion_order.length },
      plannedPath: done ? r.path : null, products: S.L.products.map((p) => ({ ...p, status: "PENDING" })),
    });
  }
}

function statsHtml(r, best) {
  const row = (k, v) => `<span>${k}</span><span>${v}</span>`;
  return row("found", r.found ? "yes" : "no — " + r.reason) + row("path cost", r.cost ?? "—" + "") +
    (r.cost != null && best != null && r.cost > best ? row("", `<span style="color:#dc2626">+${(r.cost - best).toFixed(1)} vs optimal</span>`) : "") +
    row("steps", Math.max(0, r.path.length - 1)) + row("nodes expanded", r.nodes_expanded) +
    row("nodes generated", r.nodes_generated) + row("max frontier", r.max_frontier) + row("time", `${r.elapsed_ms} ms`);
}

async function runCompare() {
  const L = S.L, v = $("#cmp-target").value;
  const dst = v.startsWith("station:") ? +v.slice(8) : +v;
  try {
    cmp = await api("/api/path/compare", {
      layout: toJson(L), src: [Math.floor(L.start / L.cols), L.start % L.cols], dst: [Math.floor(dst / L.cols), dst % L.cols],
    });
  } catch (e) { banner("error", e.message); return; }
  $("#cmp-weighted").classList.toggle("hidden", !cmp.weighted);
  const best = cmp.results.find((r) => r.algorithm === "dijkstra").cost;
  for (const r of cmp.results) $(`[data-stats="${r.algorithm}"]`).innerHTML = statsHtml(r, best);
  drawMini();
  barChart($("#cmp-chart"), {
    groups: cmp.results.map((r) => ({ label: NAMES[r.algorithm], values: [r.nodes_expanded, r.cost] })),
    series: [{ name: "nodes expanded", color: "#2563eb" }, { name: "path cost", color: "#d97706" }],
  });
}

async function animateCompare() {
  if (!cmp) await runCompare();
  if (!cmp) return;
  const token = ++animToken;
  const max = Math.max(...cmp.results.map((r) => r.expansion_order.length));
  const dur = Math.min(4000, 600 + max * 4), t0 = performance.now();
  while (token === animToken) {
    const k = Math.min(1, (performance.now() - t0) / dur);
    drawMini(Math.ceil(max * k));
    if (k >= 1) break;
    await sleep(16);
  }
}

// ---------- tours ----------
function poiCenter(view, cell) {
  const L = S.L;
  return [view.ox + ((cell % L.cols) + 0.5) * view.cell, view.oy + (Math.floor(cell / L.cols) + 0.5) * view.cell];
}

function drawTour() {
  if (!tour) return;
  const cv = $("#tour-canvas"), view = computeView(cv, S.L);
  const paths = [];
  if (!tourAnim) {
    for (const r of tour.results) {
      if (!visible.has(r.strategy)) continue;
      const cells = r.legs.flat();
      paths.push({ cells, color: TOUR_COLORS[r.strategy], width: Math.max(2, view.cell * (r.strategy === "fixed" ? 0.14 : 0.22)),
        dash: r.strategy === "fixed" ? [6, 4] : null });
    }
  }
  const un = new Set(tour.unreachable);
  drawScene(cv, view, { L: S.L, paths, unreachable: un,
    orderNums: new Map((tourAnim ? tourAnim.labels : (tour.results.find((r) => visible.has(r.strategy) && r.strategy !== "fixed") || tour.chosen).labels)
      .slice(1, -1).map((l, i) => [l, i + 1])) });
  if (tourAnim) { // tour graph: straight segments between points of interest in visiting order
    const ctx = prepCanvas(cv);
    ctx.strokeStyle = "#0d9488"; ctx.lineWidth = 3; ctx.setLineDash([]);
    ctx.beginPath();
    tourAnim.order.forEach((node, i) => { const [x, y] = poiCenter(view, tour.pois[node]); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.stroke();
    if (tourAnim.seg) {
      ctx.strokeStyle = "#ea580c"; ctx.lineWidth = 5; ctx.beginPath();
      tourAnim.seg.forEach((node, i) => { const [x, y] = poiCenter(view, tour.pois[node]); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.stroke();
    }
  }
}

async function runTour() {
  try { tour = await api("/api/tour", { layout: toJson(S.L), strategy: "2opt" }); }
  catch (e) { banner("error", e.message); return; }
  tourAnim = null;
  $("#tour-toggles").innerHTML = tour.results.map((r) => `<label class="chk"><input type="checkbox" data-ts="${r.strategy}" ${visible.has(r.strategy) ? "checked" : ""}>
    <i class="ln" style="border-color:${TOUR_COLORS[r.strategy]}"></i>${NAMES[r.strategy]} (${r.cost})</label>`).join("");
  $$("[data-ts]").forEach((c) => c.addEventListener("change", () => { c.checked ? visible.add(c.dataset.ts) : visible.delete(c.dataset.ts); drawTour(); }));
  const fixed = tour.results.find((r) => r.strategy === "fixed").cost;
  const opt = tour.results.find((r) => r.strategy === "optimal");
  $("#tour-note").textContent = (tour.unreachable.length ? `Unreachable (skipped): ${tour.unreachable.join(", ")}. ` : "") +
    (tour.held_karp_enabled ? "" : "Held-Karp disabled for k > 12 (exponential O(2^k·k²)). ") + `Distance matrix: ${tour.matrix_ms} ms`;
  $("#tour-title").textContent = "Routes (real grid paths)";
  barChart($("#tour-chart"), {
    groups: tour.results.map((r) => ({ label: NAMES[r.strategy], values: [r.cost] })),
    series: [{ name: "tour cost", colors: tour.results.map((r) => TOUR_COLORS[r.strategy]) }],
  });
  $("#tour-table").innerHTML = `<table><tr><th>strategy</th><th>cost</th><th>vs fixed</th><th>gap</th><th>ms</th></tr>` +
    tour.results.map((r) => `<tr><td>${NAMES[r.strategy]}</td><td>${r.cost}</td><td>${(100 * (1 - r.cost / fixed)).toFixed(1)}%</td>
      <td>${opt ? (100 * (r.cost / opt.cost - 1)).toFixed(1) + "%" : "—"}</td><td>${r.elapsed_ms}</td></tr>`).join("") + "</table>" +
    `<div class="dim" style="margin-top:4px">order (2-opt): ${tour.results.find((r) => r.strategy === "2opt").labels.join("→")}</div>`;
  drawTour();
}

function costOf(order) {
  let c = 0;
  for (let i = 1; i < order.length; i++) c += tour.matrix[order[i - 1]][order[i]];
  return c;
}

async function animateTwoOpt() {
  if (!tour) await runTour();
  if (!tour) return;
  const nn = tour.results.find((r) => r.strategy === "nn"), two = tour.results.find((r) => r.strategy === "2opt");
  const order = nn.order.slice(), token = ++animToken;
  const labels = () => order.map((n) => tour.labels[n]);
  const title = $("#tour-title");
  tourAnim = { order, labels: labels(), seg: null };
  title.textContent = `Start: nearest-neighbour tour, cost ${costOf(order)}`;
  drawTour();
  await sleep(1200);
  if (!two.swaps.length) title.textContent = `NN tour is already 2-opt optimal (cost ${costOf(order)}) — no improving swap`;
  for (let s = 0; s < two.swaps.length && token === animToken; s++) {
    const [i, j, gain] = two.swaps[s];
    tourAnim.seg = order.slice(i - 1, j + 2);
    title.textContent = `2-opt step ${s + 1}/${two.swaps.length}: reversing ${tour.labels[order[i]]}…${tour.labels[order[j]]}`;
    drawTour(); await sleep(900);
    for (let a = i, b = j; a < b; a++, b--) [order[a], order[b]] = [order[b], order[a]];
    tourAnim.labels = labels(); tourAnim.seg = order.slice(i - 1, j + 2);
    title.textContent = `2-opt step ${s + 1}/${two.swaps.length}: reversed ${tour.labels[order[i]]}…${tour.labels[order[j]]}, saved ${gain} → cost ${costOf(order)}`;
    drawTour(); await sleep(1100);
  }
  if (token !== animToken) return;
  tourAnim.seg = null; drawTour();
  title.textContent += `  ✔ final 2-opt cost ${two.cost} (${two.sweeps} sweep${two.sweeps === 1 ? "" : "s"})`;
  await sleep(2500);
  if (token === animToken) { tourAnim = null; drawTour(); }
}

export function showCompare() {
  fillTargets();
  runCompare().then(() => runTour());
}

export function initCompare() {
  $("#cmp-run").addEventListener("click", () => { animToken++; runCompare(); });
  $("#cmp-anim").addEventListener("click", animateCompare);
  $("#tour-run").addEventListener("click", () => { animToken++; runTour(); });
  $("#tour-anim").addEventListener("click", animateTwoOpt);
  $("#cmp-target").addEventListener("change", () => { animToken++; runCompare(); });
  window.addEventListener("resize", () => { if ($("#tab-compare").classList.contains("active")) { drawMini(); drawTour(); } });
}
