// 3D warehouse view: our own tiny software renderer on a 2D canvas (no WebGL, no libraries).
// Orbit camera + perspective projection, Lambert-shaded boxes, back-face culling and a
// painter's-algorithm depth sort. It draws the SAME scene object as the 2D renderer.
import { floorColor, prepCanvas } from "./renderer.js";

export const cam = { yaw: -0.6, pitch: 0.85, zoom: 1, tx: null, tz: null, follow: false };
export function resetCam() { Object.assign(cam, { yaw: -0.6, pitch: 0.85, zoom: 1, tx: null, tz: null }); }

const H = { shelf: 1.15, wall: 1.6, block: 0.45 };
const LIGHT = norm([-0.45, 0.85, -0.3]);

function norm(v) { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; }
function hex(c) {
  if (c[0] === "#") return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)];
  const m = c.match(/[\d.]+/g); return [+m[0], +m[1], +m[2]];
}
function shade(rgb, n, amb = 0.62) {
  const d = Math.max(0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]);
  const k = amb + (1 - amb) * d;
  return `rgb(${Math.min(255, rgb[0] * k) | 0},${Math.min(255, rgb[1] * k) | 0},${Math.min(255, rgb[2] * k) | 0})`;
}

/** Camera for this frame: returns project(x,y,z) -> [sx, sy, depth] and the camera position. */
function camera(w, h, L) {
  const span = Math.max(L.rows, L.cols);
  const D = span * 1.6 / cam.zoom;
  const f = Math.min(w, h) * 0.95 / span * D / cam.zoom;
  const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  const tx = cam.tx, tz = cam.tz;
  const project = (x, y, z) => {
    const dx = x - tx, dz = z - tz;
    const rx = dx * cy - dz * sy, rz = dx * sy + dz * cy;
    const up = y * cp + rz * sp, depth = rz * cp - y * sp + D;
    const s = f / Math.max(0.1, depth);
    return [w / 2 + rx * s, h / 2 - up * s + h * 0.04, depth];
  };
  const back = -D * cp; // camera sits at depth 0: rx = 0, up = 0  →  rz = -D·cosφ, y = D·sinφ
  return { project, camPos: [tx + back * sy, D * sp, tz + back * cy] };
}

/** Box with optional rotation `rot` around the vertical axis. Returns its visible faces. */
function box(out, C, cx, cy, cz, hx, hy, hz, color, rot = 0, skip = null, key = null) {
  const cr = Math.cos(rot), sr = Math.sin(rot);
  const P = (lx, ly, lz) => [cx + lx * cr - lz * sr, cy + ly, cz + lx * sr + lz * cr];
  const R = (n) => [n[0] * cr - n[2] * sr, n[1], n[0] * sr + n[2] * cr];
  const rgb = hex(color);
  const v = [P(-hx, -hy, -hz), P(hx, -hy, -hz), P(hx, -hy, hz), P(-hx, -hy, hz),
    P(-hx, hy, -hz), P(hx, hy, -hz), P(hx, hy, hz), P(-hx, hy, hz)];
  const F = [[[4, 5, 6, 7], [0, 1, 0]], [[1, 2, 6, 5], [1, 0, 0]], [[3, 0, 4, 7], [-1, 0, 0]],
    [[2, 3, 7, 6], [0, 0, 1]], [[0, 1, 5, 4], [0, 0, -1]]];
  const faces = [];
  for (let i = 0; i < F.length; i++) {
    if (skip && skip[i]) continue;
    const n = R(F[i][1]), q = F[i][0];
    const fc = [(v[q[0]][0] + v[q[2]][0]) / 2, (v[q[0]][1] + v[q[2]][1]) / 2, (v[q[0]][2] + v[q[2]][2]) / 2];
    if (n[0] * (C.camPos[0] - fc[0]) + n[1] * (C.camPos[1] - fc[1]) + n[2] * (C.camPos[2] - fc[2]) <= 0) continue;
    faces.push({ pts: q.map((k) => C.project(...v[k])), fill: shade(rgb, n), d: dist(C.camPos, fc) });
  }
  if (faces.length) out.push({ d: key ?? dist(C.camPos, [cx, cy, cz]), faces });
}
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

function poly(ctx, pts, fill, stroke) {
  ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
  if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); } else { ctx.strokeStyle = fill; ctx.lineWidth = 0.6; ctx.stroke(); }
}

function floorLine(ctx, C, L, cells, color, width, dash) {
  if (!cells || cells.length < 2) return;
  ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineJoin = "round"; ctx.lineCap = "round";
  if (dash) ctx.setLineDash(dash);
  ctx.beginPath();
  cells.forEach((cid, i) => {
    const [x, y] = C.project(cid % L.cols + 0.5, 0.04, Math.floor(cid / L.cols) + 0.5);
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
  });
  ctx.stroke(); ctx.restore();
}

function label(ctx, x, y, text, bg, fg, size) {
  ctx.font = `bold ${size}px system-ui, sans-serif`;
  const w = ctx.measureText(text).width + size * 0.8, h = size * 1.45;
  ctx.fillStyle = bg; ctx.beginPath(); ctx.roundRect(x - w / 2, y - h / 2, w, h, h / 2); ctx.fill();
  ctx.fillStyle = fg; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(text, x, y + 0.5);
}

/** Draw the scene (same object the 2D renderer gets) in 3D. */
export function drawScene3D(canvas, s) {
  const ctx = prepCanvas(canvas), L = s.L, w = canvas.clientWidth, h = canvas.clientHeight;
  if (cam.tx === null) { cam.tx = L.cols / 2; cam.tz = L.rows / 2; }
  if (cam.follow && s.robot) {
    cam.tx += (s.robot.x + 0.5 - cam.tx) * 0.08; cam.tz += (s.robot.y + 0.5 - cam.tz) * 0.08;
  }
  const C = camera(w, h, L);
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, "#f4f7fb"); g.addColorStop(1, "#dfe6ef");
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);

  const typeAt = (cid) => (s.blocked && s.blocked.has(cid) ? 3 : L.cells[cid]);
  // ---- floor slab + tiles ----
  const slab = [];
  box(slab, C, L.cols / 2, -0.15, L.rows / 2, L.cols / 2 + 0.3, 0.15, L.rows / 2 + 0.3, "#cbd5e1");
  for (const it of slab) for (const f of it.faces) poly(ctx, f.pts, f.fill);
  const heatA = new Float32Array(L.cells.length);
  if (s.heat && s.heat.order) {
    const ord = s.heat.order, upto = Math.min(ord.length, s.heat.upto ?? ord.length);
    for (let i = 0; i < upto; i++) heatA[ord[i]] = 0.1 + 0.32 * (1 - i / Math.max(1, ord.length));
  }
  const heatRgb = (s.heat && s.heat.color ? s.heat.color : "37,99,235").split(",").map(Number);
  for (let r = 0; r < L.rows; r++) for (let c = 0; c < L.cols; c++) {
    const cid = r * L.cols + c;
    let rgb = hex(floorColor(L.costs[cid]));
    if (heatA[cid]) { const a = heatA[cid]; rgb = rgb.map((v, i) => v * (1 - a) + heatRgb[i] * a); }
    if (cid === L.station) rgb = [204, 240, 235];
    const p = [C.project(c, 0, r), C.project(c + 1, 0, r), C.project(c + 1, 0, r + 1), C.project(c, 0, r + 1)];
    poly(ctx, p, `rgb(${rgb[0] | 0},${rgb[1] | 0},${rgb[2] | 0})`, "rgba(15,23,42,0.08)");
  }
  // ---- sensor diamond, trail, paths (on the floor, under raised objects) ----
  if (s.robot && s.sensor) {
    const x = s.robot.x + 0.5, z = s.robot.y + 0.5, R = s.sensor + 0.5;
    const p = [C.project(x, 0.02, z - R), C.project(x + R, 0.02, z), C.project(x, 0.02, z + R), C.project(x - R, 0.02, z)];
    ctx.save(); ctx.setLineDash([5, 4]); ctx.lineWidth = 1.3;
    poly(ctx, p, "rgba(37,99,235,0.10)", "rgba(37,99,235,0.55)"); ctx.restore();
  }
  const px = Math.max(2, Math.min(w, h) / Math.max(L.rows, L.cols) * 0.22 * cam.zoom);
  if (s.trail) floorLine(ctx, C, L, s.trail, "rgba(13,148,136,0.5)", px * 1.1);
  for (const p of s.paths || []) floorLine(ctx, C, L, p.cells, p.color, px, p.dash);
  if (s.plannedPath) {
    const re = s.pathKind === "replan";
    floorLine(ctx, C, L, s.plannedPath, re ? "#ea580c" : "#2563eb", px, re ? [px * 2.2, px * 1.5] : null);
  }
  // ---- raised objects ----
  const items = [];
  const same = (r, c, t) => r >= 0 && c >= 0 && r < L.rows && c < L.cols && typeAt(r * L.cols + c) === t;
  for (let r = 0; r < L.rows; r++) for (let c = 0; c < L.cols; c++) {
    const cid = r * L.cols + c, t = typeAt(cid);
    if (t === 0) continue;
    // skip faces shared with an identical neighbour (top, +x, -x, +z, -z)
    const skip = [false, same(r, c + 1, t), same(r, c - 1, t), same(r + 1, c, t), same(r - 1, c, t)];
    if (t === 1) {
      box(items, C, c + 0.5, H.shelf / 2, r + 0.5, 0.5, H.shelf / 2, 0.5, "#8b9bb0", 0, skip);
      // boxes stacked on the rack (deterministic colours per cell)
      const k = (cid * 2654435761) >>> 0, hues = ["#d6a86b", "#c9925a", "#e0b97f", "#b98552"];
      box(items, C, c + 0.5, H.shelf + 0.16, r + 0.5, 0.32, 0.16, 0.32, hues[k % 4]);
    } else if (t === 2) box(items, C, c + 0.5, H.wall / 2, r + 0.5, 0.5, H.wall / 2, 0.5, "#475569", 0, skip);
    else { // blocked: hazard barrier
      box(items, C, c + 0.5, H.block / 2, r + 0.5, 0.42, H.block / 2, 0.42, "#f59e0b");
      box(items, C, c + 0.5, H.block + 0.05, r + 0.5, 0.46, 0.05, 0.46, "#dc2626");
    }
  }
  // station marker: low teal pillar with a roof
  {
    const c = L.station % L.cols + 0.5, r = Math.floor(L.station / L.cols) + 0.5;
    box(items, C, c, 0.06, r, 0.42, 0.06, 0.42, "#0d9488");
  }
  const t = performance.now() / 1000;
  const prods = s.products || L.products.map((p) => ({ ...p, status: "PENDING" }));
  const tags = [];
  for (const p of prods) {
    const c = p.cell % L.cols + 0.5, r = Math.floor(p.cell / L.cols) + 0.5;
    const unreach = p.status === "UNREACHABLE" || (s.unreachable && s.unreachable.has(p.label));
    const picked = p.status === "PICKED";
    const bob = picked ? 0 : 0.05 * Math.sin(t * 2.5 + p.cell);
    box(items, C, c, 0.22 + bob, r, 0.24, 0.2, 0.24, picked ? "#e2e8f0" : unreach ? "#dc2626" : "#f59e0b");
    const n = s.orderNums && s.orderNums.get(p.label);
    tags.push({ at: C.project(c, 0.75 + bob, r), text: picked ? "✓" : unreach ? `${p.label} ✕` : n ? `${p.label} · ${n}` : p.label,
      bg: picked ? "#94a3b8" : unreach ? "#dc2626" : "#b45309" });
  }
  // robot: one item whose faces are depth-sorted together
  if (s.robot) {
    const x = s.robot.x + 0.5, z = s.robot.y + 0.5, a = s.robot.angle, failed = s.robot.failed;
    const part = [], body = failed ? "#dc2626" : "#2563eb", dark = failed ? "#7f1d1d" : "#1e3a8a";
    const ca = Math.cos(a), sa = Math.sin(a);
    const at = (lx, lz) => [x + lx * ca - lz * sa, z + lx * sa + lz * ca];
    for (const [lx, lz] of [[0.2, 0.26], [-0.2, 0.26], [0.2, -0.26], [-0.2, -0.26]]) {
      const [wx, wz] = at(lx, lz); box(part, C, wx, 0.09, wz, 0.09, 0.09, 0.05, "#334155", a);
    }
    box(part, C, x, 0.36, z, 0.32, 0.2, 0.26, body, a);
    const [hx, hz] = at(0.02, 0);
    box(part, C, hx, 0.73, hz, 0.24, 0.17, 0.22, "#f8fafc", a);
    for (const lz of [-0.1, 0.1]) {
      const [ex, ez] = at(0.25, lz); box(part, C, ex, 0.76, ez, 0.02, 0.05, 0.045, failed ? "#dc2626" : "#1e3a8a", a);
    }
    box(part, C, x, 0.98, z, 0.015, 0.09, 0.015, dark, a);
    const blink = failed ? "#dc2626" : Math.sin(t * 5) > 0 ? "#fbbf24" : "#f59e0b";
    box(part, C, x, 1.1, z, 0.05, 0.05, 0.05, blink, a);
    const faces = []; for (const it of part) faces.push(...it.faces);
    faces.sort((p, q) => q.d - p.d);
    items.push({ d: dist(C.camPos, [x, 0.5, z]), faces, robot: [x, z] });
  }
  // shadows + painter's algorithm (far → near)
  items.sort((p, q) => q.d - p.d);
  for (const it of items) {
    if (it.robot) { // soft shadow first
      const [x, z] = it.robot, R = 0.4;
      const p = []; for (let i = 0; i < 16; i++) { const an = i / 16 * Math.PI * 2; p.push(C.project(x + Math.cos(an) * R, 0.01, z + Math.sin(an) * R)); }
      poly(ctx, p, "rgba(15,23,42,0.18)", "rgba(0,0,0,0)");
    }
    for (const f of it.faces) poly(ctx, f.pts, f.fill);
  }
  // labels on top
  const fs = Math.max(9, Math.min(13, Math.min(w, h) / Math.max(L.rows, L.cols) * 0.42 * cam.zoom));
  for (const g2 of tags) label(ctx, g2.at[0], g2.at[1], g2.text, g2.bg, "#fff", fs);
  const st = C.project(L.station % L.cols + 0.5, 0.5, Math.floor(L.station / L.cols) + 0.5);
  label(ctx, st[0], st[1], "HOME", "#0d9488", "#fff", fs);
}

/** Orbit (left-drag), pan (right-drag), zoom (wheel), reset (double-click). */
export function initView3D(canvas) {
  let drag = null;
  canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  canvas.addEventListener("mousedown", (e) => { drag = { x: e.clientX, y: e.clientY, b: e.button }; });
  window.addEventListener("mouseup", () => { drag = null; });
  window.addEventListener("mousemove", (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.x = e.clientX; drag.y = e.clientY;
    if (drag.b === 0) {
      cam.yaw -= dx * 0.008;
      cam.pitch = Math.max(0.2, Math.min(1.45, cam.pitch + dy * 0.006));
    } else if (cam.tx !== null) {
      const k = 0.04 / cam.zoom, cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
      cam.tx -= (dx * cy + dy * sy) * k; cam.tz -= (-dx * sy + dy * cy) * k;
    }
  });
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    cam.zoom = Math.max(0.5, Math.min(6, cam.zoom * (e.deltaY < 0 ? 1.12 : 1 / 1.12)));
  }, { passive: false });
  canvas.addEventListener("dblclick", resetCam);
}
