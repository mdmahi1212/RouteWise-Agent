// App entry: wiring, tabs, presets, import/export, validation, render loop, shortcuts.
import { api, fromJson, toJson } from "./api.js";
import { initBench, showBench } from "./bench.js";
import { initCompare, showCompare } from "./compare.js";
import { initEditor, setTool } from "./editor.js";
import { banner, orderLabels, renderAll } from "./panels.js";
import { chaos, discardSim, pause, play, reset, step } from "./player.js";
import { computeView, drawScene } from "./renderer.js";
import { $, $$, S } from "./store.js";
import { cam, drawScene3D, initView3D, resetCam } from "./view3d.js";

const ANGLE = { R: 0, D: Math.PI / 2, L: Math.PI, U: -Math.PI / 2 };
const TOOLS = ["floor", "shelf", "wall", "cost", "product", "start", "obstacle", "erase"];

// ---------- layout loading & validation ----------
function setLayout(j) {
  S.L = fromJson(j);
  S.zoom = 1; S.pan = { x: 0, y: 0 };
  $("#g-rows").value = S.L.rows; $("#g-cols").value = S.L.cols;
  discardSim();
  banner("", "");
  scheduleValidate(0);
}

let vTimer = null;
function scheduleValidate(delay = 250) {
  clearTimeout(vTimer);
  vTimer = setTimeout(validateNow, delay);
}

async function validateNow() {
  const lay = toJson(S.L);
  try {
    S.validation = await api("/api/layout/validate", { layout: lay });
    S.preview = S.validation.ok ? await api("/api/tour", { layout: lay, strategy: $("#strategy").value }) : null;
  } catch (e) {
    S.validation = { ok: false, errors: [e.message], warnings: [], reachability: [] };
    S.preview = null;
  }
  renderAll();
}

async function loadPreset(key) {
  try { setLayout(await api(`/api/presets/${key}`)); } catch (e) { banner("error", e.message); }
}

function download(name, text, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

async function importFile(file) {
  const text = await file.text();
  try {
    const out = await api("/api/layout/import", { text });
    out.layout.name = file.name;
    setLayout(out.layout);
    banner("success", `Imported ${file.name}`);
  } catch (e) { banner("error", `Import failed: ${e.message}`); }
}

// ---------- render loop ----------
function robotDisplay() {
  const s = S.sim, L = S.L;
  if (!s) return null;
  let x = s.pos % L.cols, y = Math.floor(s.pos / L.cols);
  const a = S.robotAnim;
  if (a && a.from !== a.to) {
    const k = Math.min(1, (performance.now() - a.t0) / a.dur);
    const fx = a.from % L.cols, fy = Math.floor(a.from / L.cols);
    x = fx + (x - fx) * k; y = fy + (y - fy) * k;
  }
  return { x, y, angle: ANGLE[s.heading] ?? 0, failed: s.state === "FAILED" };
}

function frame() {
  const cv = $("#grid");
  if (S.L && $("#tab-simulate").classList.contains("active")) {
    const s = S.sim, ov = S.overlays;
    const unreachable = new Set();
    if (!s && S.validation) for (const r of S.validation.reachability || []) if (!r.reachable) unreachable.add(r.label);
    const orderNums = new Map();
    if (ov.order) orderLabels().forEach((l, i) => orderNums.set(l, i + 1));
    const previewPaths = [];
    if (!s && ov.path && S.preview && S.preview.chosen)
      for (const leg of S.preview.chosen.legs) previewPaths.push({ cells: leg, color: "rgba(59,130,246,0.55)" });
    const scene = {
      L: S.L,
      blocked: s ? new Set(s.world_blocked) : null,
      known: s && ov.known ? new Set(s.known_blocked) : null,
      heat: ov.heat ? S.heat : null,
      trail: s && ov.trail ? s.trajectory : null,
      paths: previewPaths,
      plannedPath: s && ov.path ? s.path : null, pathKind: s ? s.path_kind : null,
      products: s ? s.products : null, unreachable,
      robot: robotDisplay(), sensor: s && ov.sensor ? s.sensor_radius : 0,
      orderNums, showCosts: ov.costs, hover: S.hover,
    };
    if (S.view3d) drawScene3D($("#grid3d"), scene);
    else drawScene(cv, computeView(cv, S.L, S.zoom, S.pan), scene);
  }
  requestAnimationFrame(frame);
}

// ---------- 2D / 3D view ----------
function setView(is3d) {
  S.view3d = is3d;
  $$("#view-mode button").forEach((b) => b.classList.toggle("on", (b.dataset.v === "3d") === is3d));
  $("#grid").classList.toggle("hidden", is3d);
  $("#grid3d").classList.toggle("hidden", !is3d);
  $$(".v3-only").forEach((el) => el.classList.toggle("hidden", !is3d));
  $("#hover").classList.add("hidden");
  $("#view-hint").textContent = is3d ? "drag = orbit · right-drag = pan · scroll = zoom · edit the layout in 2D"
    : "scroll = zoom · right-drag = pan";
}

// ---------- wiring ----------
function switchTab(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".tab-page").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  if (name !== "simulate") pause();
  if (name === "compare") showCompare();
  if (name === "bench") showBench();
}

function updateBfsWarn() {
  const weighted = S.L && S.L.costs.some((c, i) => c > 1 && S.L.cells[i] === 0);
  $("#bfs-warn").classList.toggle("hidden", !($("#algorithm").value === "bfs" && weighted));
}

async function init() {
  const presets = await api("/api/presets");
  $("#preset").innerHTML = '<option value="" disabled>Load preset…</option>' +
    presets.map((p) => `<option value="${p.key}">${p.name}</option>`).join("");
  $("#preset").value = "normal_pick_run";
  $("#preset").addEventListener("change", (e) => loadPreset(e.target.value));

  $$(".tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));
  $$("#tools button").forEach((b) => b.addEventListener("click", () => setTool(b.dataset.tool)));
  setTool("shelf");
  $("#cost-brush").addEventListener("input", (e) => { S.costBrush = +e.target.value; $("#cost-val").textContent = e.target.value; });
  $("#speed").addEventListener("input", (e) => { S.speed = +e.target.value; $("#speed-val").textContent = e.target.value; });
  $$("[data-ov]").forEach((c) => c.addEventListener("change", () => { S.overlays[c.dataset.ov] = c.checked; }));
  $$("[data-ph]").forEach((c) => c.addEventListener("change", () => $("#log").classList.toggle(`hide-${c.dataset.ph}`, !c.checked)));
  for (const id of ["#algorithm", "#strategy", "#sensor", "#seed"]) {
    $(id).addEventListener("change", () => { discardSim(); updateBfsWarn(); if (id === "#strategy") scheduleValidate(0); });
  }

  $("#btn-play").addEventListener("click", play);
  $("#btn-step").addEventListener("click", () => { pause(); step(1); });
  $("#btn-decision").addEventListener("click", () => { pause(); step(1, true); });
  $("#btn-reset").addEventListener("click", reset);
  $("#btn-chaos").addEventListener("click", chaos);

  $("#btn-import").addEventListener("click", () => $("#file-input").click());
  $("#file-input").addEventListener("change", (e) => { if (e.target.files[0]) importFile(e.target.files[0]); e.target.value = ""; });
  $("#btn-export-json").addEventListener("click", () => download("layout.json", JSON.stringify(toJson(S.L), null, 1), "application/json"));
  $("#btn-export-txt").addEventListener("click", async () => {
    try { const out = await api("/api/layout/export", { layout: toJson(S.L) }); download("layout.txt", out.text, "text/plain"); }
    catch (e) { banner("error", e.message); }
  });

  $("#btn-generate").addEventListener("click", async () => {
    try {
      setLayout(await api("/api/layout/generate", {
        rows: +$("#g-rows").value, cols: +$("#g-cols").value, seed: +$("#g-seed").value,
        products: +$("#g-prods").value, density: +$("#g-density").value, cost_zones: $("#g-costs").checked,
      }));
    } catch (e) { banner("error", e.message); }
  });
  $("#btn-resize").addEventListener("click", () => {
    const R = Math.max(5, Math.min(200, +$("#g-rows").value)), Cc = Math.max(5, Math.min(200, +$("#g-cols").value));
    const L = S.L, j = toJson(L), keep = (p) => p[0] < R && p[1] < Cc;
    const cells = [], costs = [];
    for (let r = 0; r < R; r++) { cells.push([]); costs.push([]); for (let c = 0; c < Cc; c++) {
      cells[r].push(r < L.rows && c < L.cols ? j.cells[r][c] : 0); costs[r].push(r < L.rows && c < L.cols ? j.costs[r][c] : 1); } }
    setLayout({ ...j, rows: R, cols: Cc, cells, costs, start: keep(j.start) ? j.start : [R - 1, 0],
      station: keep(j.station) ? j.station : [R - 1, 0], products: j.products.filter((p) => keep(p.pos)),
      events: j.events.filter((e) => keep(e.pos)) });
  });
  $("#btn-clear").addEventListener("click", () => {
    const L = S.L;
    setLayout({ ...toJson(L), cells: null, costs: null, products: [], events: [] });
  });

  $("#btn-help").addEventListener("click", () => $("#help").classList.remove("hidden"));
  $("#help-close").addEventListener("click", () => $("#help").classList.add("hidden"));
  $("#help").addEventListener("click", (e) => { if (e.target.id === "help") $("#help").classList.add("hidden"); });

  document.addEventListener("keydown", (e) => {
    if (e.target.matches("input, select, textarea")) return;
    if (e.key === "?") { $("#help").classList.toggle("hidden"); return; }
    if (e.key === "Escape") { $("#help").classList.add("hidden"); return; }
    if (!$("#tab-simulate").classList.contains("active")) return;
    if (e.key === " ") { e.preventDefault(); play(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); pause(); step(1); }
    else if (e.key === "r" || e.key === "R") reset();
    else if (e.key === "o" || e.key === "O") setTool("obstacle");
    else if (/^[1-8]$/.test(e.key)) setTool(TOOLS[+e.key - 1]);
  });

  initView3D($("#grid3d"));
  $$("#view-mode button").forEach((b) => b.addEventListener("click", () => setView(b.dataset.v === "3d")));
  $("#follow3d").addEventListener("change", (e) => { cam.follow = e.target.checked; });
  $("#reset3d").addEventListener("click", resetCam);
  initEditor(() => { updateBfsWarn(); scheduleValidate(); }, importFile);
  initCompare();
  initBench();
  await loadPreset("normal_pick_run");
  updateBfsWarn();
  requestAnimationFrame(frame);
}

init().catch((e) => banner("error", `Startup failed: ${e.message}`));
