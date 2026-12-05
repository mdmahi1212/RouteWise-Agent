// Canvas renderer for the warehouse grid. Pure drawing: everything it shows comes from
// the layout, the server's simulation state, or a real SearchResult.

const C = {
  bg: "#0b1015", floor: [27, 35, 44], warm: [120, 62, 28], shelf: "#3b4a5a", wall: "#55606b",
  grid: "rgba(255,255,255,0.035)", plan: "#3b82f6", replan: "#fb923c", trail: "rgba(34,211,238,0.45)",
  teal: "#2dd4bf", amber: "#f59e0b", red: "#ef4444", robot: "#e0f2fe",
};

let stripeCache = null;
function stripes(ctx) {
  if (stripeCache) return stripeCache;
  const p = document.createElement("canvas");
  p.width = p.height = 10;
  const g = p.getContext("2d");
  g.fillStyle = "#7f1d1d"; g.fillRect(0, 0, 10, 10);
  g.strokeStyle = "#f59e0b"; g.lineWidth = 3;
  g.beginPath(); g.moveTo(-2, 12); g.lineTo(12, -2); g.moveTo(-2, 2); g.lineTo(2, -2); g.moveTo(8, 12); g.lineTo(12, 8); g.stroke();
  stripeCache = ctx.createPattern(p, "repeat");
  return stripeCache;
}

export function floorColor(cost) {
  const t = (cost - 1) / 8;
  const m = (i) => Math.round(C.floor[i] + (C.warm[i] - C.floor[i]) * t);
  return `rgb(${m(0)},${m(1)},${m(2)})`;
}

// View transform: fit the grid into the canvas, then apply zoom + pan.
export function computeView(canvas, L, zoom = 1, pan = { x: 0, y: 0 }) {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  const base = Math.max(2, Math.min((w - 16) / L.cols, (h - 16) / L.rows));
  const cell = base * zoom;
  const ox = (w - cell * L.cols) / 2 + pan.x, oy = (h - cell * L.rows) / 2 + pan.y;
  return { cell, ox, oy, w, h };
}

export function cellAt(view, L, x, y) {
  const c = Math.floor((x - view.ox) / view.cell), r = Math.floor((y - view.oy) / view.cell);
  if (r < 0 || c < 0 || r >= L.rows || c >= L.cols) return -1;
  return r * L.cols + c;
}

export function prepCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

function center(view, L, cid) {
  const r = Math.floor(cid / L.cols), c = cid % L.cols;
  return [view.ox + (c + 0.5) * view.cell, view.oy + (r + 0.5) * view.cell];
}

function polyline(ctx, view, L, cells, color, width, dash) {
  if (!cells || cells.length < 2) return;
  ctx.save();
  ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineJoin = "round"; ctx.lineCap = "round";
  if (dash) ctx.setLineDash(dash);
  ctx.beginPath();
  cells.forEach((cid, i) => { const [x, y] = center(view, L, cid); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
  ctx.stroke();
  ctx.restore();
}

function house(ctx, x, y, s, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x, y - s * 0.42); ctx.lineTo(x + s * 0.4, y - s * 0.05); ctx.lineTo(x + s * 0.28, y - s * 0.05);
  ctx.lineTo(x + s * 0.28, y + s * 0.36); ctx.lineTo(x - s * 0.28, y + s * 0.36); ctx.lineTo(x - s * 0.28, y - s * 0.05);
  ctx.lineTo(x - s * 0.4, y - s * 0.05); ctx.closePath(); ctx.fill();
}

/**
 * scene = { L, cellsOverride?, blocked?: Set, heat?: {order, upto}, paths?: [{cells,color,width,dash}],
 *   trail?, plannedPath?, pathKind?, products?: [{label,cell,status}], unreachable?: Set,
 *   robot?: {x, y, angle} (cell coords), sensor?: r, orderNums?: Map(label->n), showCosts?, hover?, known?: Set }
 */
export function drawScene(canvas, view, s) {
  const ctx = prepCanvas(canvas);
  const L = s.L, cs = view.cell;
  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, view.w, view.h);
  const pat = stripes(ctx);
  // cells
  for (let r = 0; r < L.rows; r++) {
    for (let c = 0; c < L.cols; c++) {
      const cid = r * L.cols + c;
      const x = view.ox + c * cs, y = view.oy + r * cs;
      if (x > view.w || y > view.h || x + cs < 0 || y + cs < 0) continue;
      let t = L.cells[cid];
      if (s.blocked && s.blocked.has(cid)) t = 3;
      if (t === 0) ctx.fillStyle = floorColor(L.costs[cid]);
      else if (t === 1) ctx.fillStyle = C.shelf;
      else if (t === 2) ctx.fillStyle = C.wall;
      else ctx.fillStyle = pat;
      ctx.fillRect(x, y, cs + 0.5, cs + 0.5);
      if (t === 1 && cs > 6) { ctx.fillStyle = "rgba(255,255,255,0.06)"; ctx.fillRect(x + 1, y + 1, cs - 2, 2); }
    }
  }
  // the robot's known obstacles that are NOT in the world (stale knowledge) / known-map mode
  if (s.known) {
    ctx.strokeStyle = "rgba(251,146,60,0.9)"; ctx.lineWidth = Math.max(1, cs * 0.08);
    for (const cid of s.known) {
      const r = Math.floor(cid / L.cols), c = cid % L.cols;
      ctx.strokeRect(view.ox + c * cs + 2, view.oy + r * cs + 2, cs - 4, cs - 4);
    }
  }
  if (cs > 9) { // grid lines
    ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.beginPath();
    for (let r = 0; r <= L.rows; r++) { ctx.moveTo(view.ox, view.oy + r * cs); ctx.lineTo(view.ox + L.cols * cs, view.oy + r * cs); }
    for (let c = 0; c <= L.cols; c++) { ctx.moveTo(view.ox + c * cs, view.oy); ctx.lineTo(view.ox + c * cs, view.oy + L.rows * cs); }
    ctx.stroke();
  }
  // explored-cells heat overlay (fades in expansion order)
  if (s.heat && s.heat.order && s.heat.order.length) {
    const ord = s.heat.order, upto = Math.min(ord.length, s.heat.upto ?? ord.length);
    const col = s.heat.color || "56,189,248";
    for (let i = 0; i < upto; i++) {
      const cid = ord[i], r = Math.floor(cid / L.cols), c = cid % L.cols;
      const a = 0.12 + 0.42 * (1 - i / Math.max(1, ord.length));
      ctx.fillStyle = `rgba(${col},${a.toFixed(3)})`;
      ctx.fillRect(view.ox + c * cs, view.oy + r * cs, cs, cs);
    }
    if (upto < ord.length && upto > 0) { // frontier highlight
      const cid = ord[upto - 1], r = Math.floor(cid / L.cols), c = cid % L.cols;
      ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.fillRect(view.ox + c * cs, view.oy + r * cs, cs, cs);
    }
  }
  if (s.showCosts && cs > 13) {
    ctx.fillStyle = "rgba(255,255,255,0.55)"; ctx.font = `${Math.floor(cs * 0.42)}px monospace`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    for (let cid = 0; cid < L.cells.length; cid++) {
      if (L.cells[cid] === 0 && L.costs[cid] > 1) { const [x, y] = center(view, L, cid); ctx.fillText(L.costs[cid], x, y); }
    }
  }
  // trail, extra paths, planned path
  if (s.trail) polyline(ctx, view, L, s.trail, C.trail, Math.max(2, cs * 0.22));
  for (const p of s.paths || []) polyline(ctx, view, L, p.cells, p.color, p.width ?? Math.max(2, cs * 0.18), p.dash);
  if (s.plannedPath) {
    const replan = s.pathKind === "replan";
    polyline(ctx, view, L, s.plannedPath, replan ? C.replan : C.plan, Math.max(2, cs * 0.2),
      replan ? [Math.max(4, cs * 0.45), Math.max(3, cs * 0.3)] : null);
  }
  // start / station
  const [sx, sy] = center(view, L, L.station);
  ctx.fillStyle = "rgba(45,212,191,0.18)"; ctx.fillRect(sx - cs / 2, sy - cs / 2, cs, cs);
  house(ctx, sx, sy, cs * 0.9, C.teal);
  if (L.start !== L.station) {
    const [x, y] = center(view, L, L.start);
    ctx.strokeStyle = C.teal; ctx.lineWidth = Math.max(1.5, cs * 0.1);
    ctx.strokeRect(x - cs * 0.36, y - cs * 0.36, cs * 0.72, cs * 0.72);
    if (cs > 12) { ctx.fillStyle = C.teal; ctx.font = `bold ${Math.floor(cs * 0.45)}px sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("S", x, y); }
  }
  // sensor radius (Manhattan diamond)
  if (s.robot && s.sensor) {
    const x = view.ox + (s.robot.x + 0.5) * cs, y = view.oy + (s.robot.y + 0.5) * cs, R = (s.sensor + 0.5) * cs;
    ctx.fillStyle = "rgba(56,189,248,0.10)"; ctx.strokeStyle = "rgba(56,189,248,0.45)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x, y - R); ctx.lineTo(x + R, y); ctx.lineTo(x, y + R); ctx.lineTo(x - R, y); ctx.closePath();
    ctx.fill(); ctx.stroke();
  }
  // products
  const prods = s.products || L.products.map((p) => ({ ...p, status: "PENDING" }));
  for (const p of prods) {
    const [x, y] = center(view, L, p.cell);
    const unreach = p.status === "UNREACHABLE" || (s.unreachable && s.unreachable.has(p.label));
    const rad = cs * 0.38;
    ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2);
    ctx.fillStyle = p.status === "PICKED" ? "#4b5563" : unreach ? C.red : C.amber;
    ctx.fill();
    if (unreach) { ctx.strokeStyle = "#fecaca"; ctx.lineWidth = Math.max(1.5, cs * 0.08); ctx.stroke(); }
    if (cs > 8) {
      ctx.fillStyle = p.status === "PICKED" ? "#d1d5db" : "#111";
      ctx.font = `bold ${Math.floor(cs * (p.label.length > 1 ? 0.34 : 0.46))}px sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      const sym = p.status === "PICKED" ? "✓" : unreach ? "✕" : p.label;
      ctx.fillText(sym, x, y + 0.5);
    }
    const n = s.orderNums && s.orderNums.get(p.label);
    if (n && cs > 10 && p.status !== "PICKED") {
      const bx = x + rad * 0.85, by = y - rad * 0.85, br = Math.max(5, cs * 0.2);
      ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fillStyle = "#0e4a66"; ctx.fill();
      ctx.fillStyle = "#e0f2fe"; ctx.font = `bold ${Math.floor(br * 1.25)}px sans-serif`; ctx.fillText(n, bx, by + 0.5);
    }
  }
  // robot
  if (s.robot) {
    const x = view.ox + (s.robot.x + 0.5) * cs, y = view.oy + (s.robot.y + 0.5) * cs;
    ctx.save(); ctx.translate(x, y); ctx.rotate(s.robot.angle);
    ctx.shadowColor = "rgba(56,189,248,0.9)"; ctx.shadowBlur = 10;
    ctx.fillStyle = s.robot.failed ? C.red : C.robot;
    const k = cs * 0.42;
    ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(-k * 0.75, k * 0.8); ctx.lineTo(-k * 0.4, 0); ctx.lineTo(-k * 0.75, -k * 0.8); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  if (s.hover != null && s.hover >= 0) {
    const r = Math.floor(s.hover / L.cols), c = s.hover % L.cols;
    ctx.strokeStyle = "rgba(255,255,255,0.8)"; ctx.lineWidth = 1.5;
    ctx.strokeRect(view.ox + c * cs + 0.5, view.oy + r * cs + 0.5, cs - 1, cs - 1);
  }
}
