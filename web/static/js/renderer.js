// Canvas renderer for the warehouse grid. Pure drawing: everything it shows comes from
// the layout, the server's simulation state, or a real SearchResult.

const C = {
  bg: "#e9eef5", floor: [255, 255, 255], warm: [251, 176, 96], shelf: "#8796ab", shelfTop: "#a3b0c2", shelfEdge: "#6b7a90",
  wall: "#475569", grid: "rgba(15,23,42,0.07)", plan: "#2563eb", replan: "#ea580c", trail: "rgba(13,148,136,0.42)",
  teal: "#0d9488", amber: "#f59e0b", amberEdge: "#b45309", red: "#dc2626", heat: "37,99,235",
};

let stripeCache = null;
function stripes(ctx) {
  if (stripeCache) return stripeCache;
  const p = document.createElement("canvas");
  p.width = p.height = 10;
  const g = p.getContext("2d");
  g.fillStyle = "#fbbf24"; g.fillRect(0, 0, 10, 10);
  g.strokeStyle = "#dc2626"; g.lineWidth = 3;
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
      if (t === 1 && cs > 6) { // shelf: lighter top face + darker front edge
        ctx.fillStyle = C.shelfTop; ctx.fillRect(x + 1, y + 1, cs - 2, Math.max(2, cs * 0.18));
        ctx.fillStyle = C.shelfEdge; ctx.fillRect(x, y + cs - Math.max(1, cs * 0.1), cs + 0.5, Math.max(1, cs * 0.1));
      }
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
  ctx.strokeStyle = "rgba(15,23,42,0.25)"; ctx.lineWidth = 1;
  ctx.strokeRect(view.ox - 0.5, view.oy - 0.5, L.cols * cs + 1, L.rows * cs + 1);
  if (cs > 7) { // grid lines
    ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.beginPath();
    for (let r = 0; r <= L.rows; r++) { ctx.moveTo(view.ox, view.oy + r * cs); ctx.lineTo(view.ox + L.cols * cs, view.oy + r * cs); }
    for (let c = 0; c <= L.cols; c++) { ctx.moveTo(view.ox + c * cs, view.oy); ctx.lineTo(view.ox + c * cs, view.oy + L.rows * cs); }
    ctx.stroke();
  }
  // explored-cells heat overlay (fades in expansion order)
  if (s.heat && s.heat.order && s.heat.order.length) {
    const ord = s.heat.order, upto = Math.min(ord.length, s.heat.upto ?? ord.length);
    const col = s.heat.color || C.heat;
    for (let i = 0; i < upto; i++) {
      const cid = ord[i], r = Math.floor(cid / L.cols), c = cid % L.cols;
      const a = 0.08 + 0.30 * (1 - i / Math.max(1, ord.length));
      ctx.fillStyle = `rgba(${col},${a.toFixed(3)})`;
      ctx.fillRect(view.ox + c * cs, view.oy + r * cs, cs, cs);
    }
    if (upto < ord.length && upto > 0) { // frontier highlight
      const cid = ord[upto - 1], r = Math.floor(cid / L.cols), c = cid % L.cols;
      ctx.fillStyle = "rgba(30,64,175,0.85)"; ctx.fillRect(view.ox + c * cs, view.oy + r * cs, cs, cs);
    }
  }
  if (s.showCosts && cs > 13) {
    ctx.fillStyle = "rgba(124,45,18,0.85)"; ctx.font = `${Math.floor(cs * 0.42)}px monospace`;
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
  ctx.fillStyle = "rgba(13,148,136,0.14)"; ctx.fillRect(sx - cs / 2, sy - cs / 2, cs, cs);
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
    ctx.fillStyle = "rgba(37,99,235,0.07)"; ctx.strokeStyle = "rgba(37,99,235,0.45)"; ctx.lineWidth = 1.2;
    ctx.setLineDash([4, 3]);
    ctx.beginPath(); ctx.moveTo(x, y - R); ctx.lineTo(x + R, y); ctx.lineTo(x, y + R); ctx.lineTo(x - R, y); ctx.closePath();
    ctx.fill(); ctx.stroke(); ctx.setLineDash([]);
  }
  // products
  const prods = s.products || L.products.map((p) => ({ ...p, status: "PENDING" }));
  for (const p of prods) {
    const [x, y] = center(view, L, p.cell);
    const unreach = p.status === "UNREACHABLE" || (s.unreachable && s.unreachable.has(p.label));
    const rad = cs * 0.38;
    ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2);
    ctx.fillStyle = p.status === "PICKED" ? "#e2e8f0" : unreach ? C.red : C.amber;
    ctx.fill();
    ctx.strokeStyle = p.status === "PICKED" ? "#94a3b8" : unreach ? "#7f1d1d" : C.amberEdge;
    ctx.lineWidth = Math.max(1, cs * 0.07); ctx.stroke();
    if (cs > 8) {
      ctx.fillStyle = p.status === "PICKED" ? "#64748b" : unreach ? "#fff" : "#451a03";
      ctx.font = `bold ${Math.floor(cs * (p.label.length > 1 ? 0.34 : 0.46))}px sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      const sym = p.status === "PICKED" ? "✓" : unreach ? "✕" : p.label;
      ctx.fillText(sym, x, y + 0.5);
    }
    const n = s.orderNums && s.orderNums.get(p.label);
    if (n && cs > 10 && p.status !== "PICKED") {
      const bx = x + rad * 0.85, by = y - rad * 0.85, br = Math.max(5, cs * 0.2);
      ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fillStyle = "#2563eb"; ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 1; ctx.stroke();
      ctx.fillStyle = "#fff"; ctx.font = `bold ${Math.floor(br * 1.25)}px sans-serif`; ctx.fillText(n, bx, by + 0.5);
    }
  }
  // robot
  if (s.robot) {
    const x = view.ox + (s.robot.x + 0.5) * cs, y = view.oy + (s.robot.y + 0.5) * cs;
    drawRobot(ctx, x, y, cs, s.robot.angle, s.robot.failed);
  }
  if (s.hover != null && s.hover >= 0) {
    const r = Math.floor(s.hover / L.cols), c = s.hover % L.cols;
    ctx.strokeStyle = "rgba(15,23,42,0.75)"; ctx.lineWidth = 1.5;
    ctx.strokeRect(view.ox + c * cs + 0.5, view.oy + r * cs + 0.5, cs - 1, cs - 1);
  }
}

function rrect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
}

/** Upright cartoon robot: head with eyes that look toward the heading, antenna, body, wheels. */
export function drawRobot(ctx, x, y, cs, angle, failed) {
  const k = Math.max(cs * 1.15, 16);          // a bit larger than a cell so it reads at a distance
  const dx = Math.cos(angle), dy = Math.sin(angle);
  const body = failed ? "#dc2626" : "#1d4ed8", dark = failed ? "#7f1d1d" : "#1e3a8a";
  const t = performance.now() / 1000;
  ctx.save();
  // heading arrow on the floor
  ctx.fillStyle = failed ? "rgba(220,38,38,0.55)" : "rgba(37,99,235,0.55)";
  ctx.beginPath();
  ctx.moveTo(x + dx * k * 0.62, y + dy * k * 0.62);
  ctx.lineTo(x + dx * k * 0.42 - dy * k * 0.14, y + dy * k * 0.42 + dx * k * 0.14);
  ctx.lineTo(x + dx * k * 0.42 + dy * k * 0.14, y + dy * k * 0.42 - dx * k * 0.14);
  ctx.closePath(); ctx.fill();
  // shadow
  ctx.fillStyle = "rgba(15,23,42,0.18)";
  ctx.beginPath(); ctx.ellipse(x, y + k * 0.42, k * 0.34, k * 0.08, 0, 0, Math.PI * 2); ctx.fill();
  // wheels
  ctx.fillStyle = "#334155";
  rrect(ctx, x - k * 0.3, y + k * 0.26, k * 0.16, k * 0.16, k * 0.05); ctx.fill();
  rrect(ctx, x + k * 0.14, y + k * 0.26, k * 0.16, k * 0.16, k * 0.05); ctx.fill();
  // body
  ctx.fillStyle = body; ctx.strokeStyle = dark; ctx.lineWidth = Math.max(1, k * 0.04);
  rrect(ctx, x - k * 0.3, y + k * 0.0, k * 0.6, k * 0.3, k * 0.08); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#93c5fd"; // chest light
  ctx.beginPath(); ctx.arc(x, y + k * 0.15, k * 0.06, 0, Math.PI * 2); ctx.fill();
  // antenna
  ctx.strokeStyle = dark; ctx.lineWidth = Math.max(1, k * 0.035);
  ctx.beginPath(); ctx.moveTo(x, y - k * 0.3); ctx.lineTo(x, y - k * 0.44); ctx.stroke();
  ctx.fillStyle = failed ? "#dc2626" : `rgba(245,158,11,${0.65 + 0.35 * Math.sin(t * 5)})`;
  ctx.beginPath(); ctx.arc(x, y - k * 0.46, k * 0.06, 0, Math.PI * 2); ctx.fill();
  // head
  ctx.fillStyle = "#f8fafc"; ctx.strokeStyle = dark; ctx.lineWidth = Math.max(1, k * 0.045);
  rrect(ctx, x - k * 0.27, y - k * 0.31, k * 0.54, k * 0.3, k * 0.09); ctx.fill(); ctx.stroke();
  // eyes
  const ex = k * 0.11, ey = y - k * 0.16, er = k * 0.065;
  if (failed) {
    ctx.strokeStyle = "#dc2626"; ctx.lineWidth = Math.max(1, k * 0.035);
    for (const sx of [-ex, ex]) {
      ctx.beginPath(); ctx.moveTo(x + sx - er, ey - er); ctx.lineTo(x + sx + er, ey + er);
      ctx.moveTo(x + sx + er, ey - er); ctx.lineTo(x + sx - er, ey + er); ctx.stroke();
    }
  } else {
    for (const sx of [-ex, ex]) {
      ctx.fillStyle = "#1e3a8a"; ctx.beginPath(); ctx.arc(x + sx, ey, er, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x + sx + dx * er * 0.45, ey + dy * er * 0.45, er * 0.4, 0, Math.PI * 2); ctx.fill();
    }
  }
  ctx.restore();
}
