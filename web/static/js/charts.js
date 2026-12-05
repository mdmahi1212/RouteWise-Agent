// Minimal offline chart helpers (bar + line) drawn on <canvas>. No external library needed.
import { prepCanvas } from "./renderer.js";

const AX = "#64748b", GRID = "rgba(15,23,42,0.08)", TXT = "#334155";
export const PALETTE = { bfs: "#7c3aed", dijkstra: "#2563eb", astar: "#0d9488", dfs: "#db2777", bellman_ford: "#0891b2", fixed: "#94a3b8", nn: "#d97706", "2opt": "#0d9488", optimal: "#16a34a" };

function fmt(v) {
  if (v == null) return "—";
  if (Math.abs(v) >= 1000) return (v / 1000).toFixed(1) + "k";
  return Number.isInteger(v) ? String(v) : v.toFixed(v < 10 ? 2 : 1);
}

function niceMax(v) {
  if (v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v))), m = v / p;
  return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

/** Grouped bar chart. groups: [{label, values:[...]}], series: [{name,color}] */
export function barChart(canvas, { groups, series, title }) {
  const ctx = prepCanvas(canvas), w = canvas.clientWidth, h = canvas.clientHeight;
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 40, r: 8, t: title ? 18 : 8, b: 34 };
  const ph = h - pad.t - pad.b, pw = w - pad.l - pad.r;
  ctx.font = "11px sans-serif"; ctx.textBaseline = "middle";
  if (title) { ctx.fillStyle = AX; ctx.textAlign = "left"; ctx.fillText(title, pad.l, 9); }
  // each group may have its own scale -> normalise per series index across groups
  const maxBy = series.map((_, si) => niceMax(Math.max(0, ...groups.map((g) => g.values[si] ?? 0))));
  const gw = pw / groups.length, bw = Math.min(28, (gw - 10) / series.length);
  ctx.strokeStyle = GRID;
  for (let i = 0; i <= 4; i++) { const y = pad.t + ph * (i / 4); ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke(); }
  groups.forEach((g, gi) => {
    const gx = pad.l + gi * gw + (gw - bw * series.length) / 2;
    series.forEach((s, si) => {
      const v = g.values[si];
      const bh = v == null ? 0 : (v / maxBy[si]) * ph;
      ctx.fillStyle = s.colors ? s.colors[gi] : s.color;
      ctx.fillRect(gx + si * bw + 1, pad.t + ph - bh, bw - 2, bh);
      ctx.fillStyle = TXT; ctx.textAlign = "center";
      ctx.fillText(fmt(v), gx + si * bw + bw / 2, pad.t + ph - bh - 7);
    });
    ctx.fillStyle = AX; ctx.textAlign = "center";
    ctx.fillText(g.label, pad.l + gi * gw + gw / 2, h - pad.b + 12);
  });
  // legend
  let lx = pad.l;
  series.forEach((s) => {
    if (s.colors) return;
    ctx.fillStyle = s.color; ctx.fillRect(lx, h - 11, 9, 9);
    ctx.fillStyle = AX; ctx.textAlign = "left"; ctx.fillText(s.name, lx + 12, h - 6);
    lx += ctx.measureText(s.name).width + 26;
  });
}

/** Line chart. series: [{name,color,points:[[x,y],...]}] */
export function lineChart(canvas, { series, xLabel, yLabel }) {
  const ctx = prepCanvas(canvas), w = canvas.clientWidth, h = canvas.clientHeight;
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 48, r: 10, t: 10, b: 40 };
  const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
  const xs = series.flatMap((s) => s.points.map((p) => p[0])), ys = series.flatMap((s) => s.points.map((p) => p[1]));
  if (!xs.length) return;
  const xmax = Math.max(...xs), xmin = Math.min(0, ...xs), ymax = niceMax(Math.max(...ys));
  const X = (x) => pad.l + ((x - xmin) / (xmax - xmin || 1)) * pw, Y = (y) => pad.t + ph - (y / ymax) * ph;
  ctx.font = "11px sans-serif"; ctx.strokeStyle = GRID; ctx.fillStyle = AX; ctx.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const v = (ymax * i) / 4, y = Y(v);
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
    ctx.textAlign = "right"; ctx.fillText(fmt(v), pad.l - 4, y);
  }
  ctx.textAlign = "center";
  [...new Set(xs)].forEach((x) => ctx.fillText(fmt(x), X(x), h - pad.b + 12));
  if (xLabel) ctx.fillText(xLabel, pad.l + pw / 2, h - 18);
  if (yLabel) { ctx.save(); ctx.translate(11, pad.t + ph / 2); ctx.rotate(-Math.PI / 2); ctx.fillText(yLabel, 0, 0); ctx.restore(); }
  let lx = pad.l;
  series.forEach((s) => {
    ctx.strokeStyle = s.color; ctx.fillStyle = s.color; ctx.lineWidth = 2;
    ctx.beginPath(); s.points.forEach((p, i) => (i ? ctx.lineTo(X(p[0]), Y(p[1])) : ctx.moveTo(X(p[0]), Y(p[1])))); ctx.stroke();
    s.points.forEach((p) => { ctx.beginPath(); ctx.arc(X(p[0]), Y(p[1]), 3, 0, 7); ctx.fill(); });
    ctx.fillRect(lx, h - 9, 9, 9); ctx.fillStyle = AX; ctx.textAlign = "left"; ctx.fillText(s.name, lx + 12, h - 4);
    lx += ctx.measureText(s.name).width + 26;
  });
}
