// Grid editor: painting tools, zoom/pan, hover info, drag-and-drop import.
import { rcStr } from "./api.js";
import { discardSim, obstacle } from "./player.js";
import { cellAt, computeView } from "./renderer.js";
import { $, S } from "./store.js";

const TYPE = { floor: 0, shelf: 1, wall: 2, obstacle: 3 };
const TYPE_NAME = ["floor", "shelf", "wall", "blocked"];
const RESERVED = new Set(["S", "H", "X", "P"]);

let onChange = () => {};
let painting = false, panning = null, lastCell = -1, shift = false;

export function nextLabel(L) {
  const used = new Set(L.products.map((p) => p.label));
  for (let i = 0; i < 26; i++) { const ch = String.fromCharCode(65 + i); if (!used.has(ch) && !RESERVED.has(ch)) return ch; }
  for (let i = 0; i < 100; i++) if (!used.has("P" + i)) return "P" + i;
  return null;
}

function edited() { discardSim(); onChange(); }

function apply(cell, first) {
  const L = S.L, tool = S.tool;
  if (cell < 0) return;
  if (tool === "obstacle" && S.simId) { // live: change the WORLD, the robot must sense it
    if (!first && cell === lastCell) return;
    const blocked = S.sim && S.sim.world_blocked.includes(cell);
    obstacle(cell, blocked ? "unblock" : "block");
    return;
  }
  const pIdx = L.products.findIndex((p) => p.cell === cell);
  const protectedCell = cell === L.start || cell === L.station;
  if (tool in TYPE) {
    if (TYPE[tool] !== 0 && (protectedCell || pIdx >= 0)) return;
    if (L.cells[cell] === TYPE[tool]) return;
    L.cells[cell] = TYPE[tool];
  } else if (tool === "cost") {
    if (L.cells[cell] !== 0 || L.costs[cell] === S.costBrush) return;
    L.costs[cell] = S.costBrush;
  } else if (tool === "erase") {
    if (pIdx >= 0) L.products.splice(pIdx, 1);
    else if (L.cells[cell] === 0 && L.costs[cell] === 1) return;
    if (!protectedCell) L.cells[cell] = 0;
    L.costs[cell] = 1;
  } else if (tool === "product") {
    if (!first) return;
    if (pIdx >= 0) L.products.splice(pIdx, 1);
    else {
      if (L.cells[cell] !== 0) { flash(`Products must sit on a floor cell (next to a shelf), not on a ${TYPE_NAME[L.cells[cell]]}`); return; }
      const lab = nextLabel(L);
      if (!lab || L.products.length >= 30) { flash("Maximum 30 products"); return; }
      L.products.push({ label: lab, cell });
    }
  } else if (tool === "start") {
    if (!first) return;
    if (L.cells[cell] !== 0) { flash("Start/station must be on a floor cell"); return; }
    if (shift) L.station = cell;
    else { if (L.station === L.start) L.station = cell; L.start = cell; }
  }
  edited();
}

let flashTimer = null;
function flash(msg) {
  const h = $("#hover");
  h.textContent = "⚠ " + msg; h.classList.remove("hidden");
  clearTimeout(flashTimer); flashTimer = setTimeout(() => h.classList.add("hidden"), 2200);
}

function hoverInfo(cell, x, y) {
  const h = $("#hover"), L = S.L;
  if (cell < 0) { h.classList.add("hidden"); return; }
  let t = L.cells[cell];
  if (S.sim && S.sim.world_blocked.includes(cell)) t = 3;
  const p = L.products.find((q) => q.cell === cell);
  let txt = `${rcStr(L, cell)} · ${TYPE_NAME[t]}` + (t === 0 ? ` · cost ${L.costs[cell]}` : "");
  if (p) txt += ` · product ${p.label}`;
  if (cell === L.start) txt += " · start";
  if (cell === L.station) txt += " · station";
  h.textContent = txt; h.classList.remove("hidden");
  h.style.left = `${x + 14}px`; h.style.top = `${y + 14}px`;
}

export function setTool(t) {
  S.tool = t;
  document.querySelectorAll("#tools button").forEach((b) => b.classList.toggle("active", b.dataset.tool === t));
  $("#cost-row").style.opacity = t === "cost" ? 1 : 0.5;
}

export function initEditor(changeCb, importFile) {
  onChange = changeCb;
  const cv = $("#grid"), wrap = $("#canvas-wrap");
  const pos = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const cellOf = (e) => { const [x, y] = pos(e); return cellAt(computeView(cv, S.L, S.zoom, S.pan), S.L, x, y); };
  cv.addEventListener("contextmenu", (e) => e.preventDefault());
  cv.addEventListener("mousedown", (e) => {
    shift = e.shiftKey;
    if (e.button === 2 || e.button === 1) { panning = { x: e.clientX, y: e.clientY, px: S.pan.x, py: S.pan.y }; return; }
    painting = true; lastCell = cellOf(e); apply(lastCell, true);
  });
  window.addEventListener("mouseup", () => { painting = false; panning = null; });
  cv.addEventListener("mousemove", (e) => {
    if (panning) { S.pan = { x: panning.px + e.clientX - panning.x, y: panning.py + e.clientY - panning.y }; return; }
    const c = cellOf(e); S.hover = c;
    const [x, y] = pos(e); hoverInfo(c, x, y);
    if (painting && c !== lastCell) { apply(c, false); lastCell = c; }
  });
  cv.addEventListener("mouseleave", () => { S.hover = -1; $("#hover").classList.add("hidden"); });
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    const f = e.deltaY < 0 ? 1.15 : 1 / 1.15;
    const nz = Math.max(0.5, Math.min(8, S.zoom * f));
    const [x, y] = pos(e), v = computeView(cv, S.L, S.zoom, S.pan);
    const gx = (x - v.ox) / v.cell, gy = (y - v.oy) / v.cell;
    S.zoom = nz;
    const nv = computeView(cv, S.L, S.zoom, S.pan);
    S.pan = { x: S.pan.x + x - (nv.ox + gx * nv.cell), y: S.pan.y + y - (nv.oy + gy * nv.cell) };
  }, { passive: false });
  cv.addEventListener("dblclick", () => { S.zoom = 1; S.pan = { x: 0, y: 0 }; });
  // drag-and-drop import
  wrap.addEventListener("dragover", (e) => { e.preventDefault(); $("#drop-hint").classList.remove("hidden"); });
  wrap.addEventListener("dragleave", () => $("#drop-hint").classList.add("hidden"));
  wrap.addEventListener("drop", (e) => {
    e.preventDefault(); $("#drop-hint").classList.add("hidden");
    if (e.dataTransfer.files[0]) importFile(e.dataTransfer.files[0]);
  });
}
