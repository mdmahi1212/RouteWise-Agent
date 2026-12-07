// 2D map drawn on a canvas. The floor is a sheet of grid paper; every object
// is a raised "token": a rounded top face with a soft highlight, a darker
// thickness edge along its bottom and a shadow on the floor, so the plan
// reads as 2D but looks solid. Clicks map straight to floor cells.
// Used for the main 2D view, the minimap and the comparison panels.
import { COLORS } from "./palette.js";

// Position of a robot at fractional tick t along a route of cells.
export function poseAt(route, t) {
  const k = Math.max(0, Math.floor(t));
  const f = Math.max(0, t - k);
  const a = route[Math.min(k, route.length - 1)];
  const b = route[Math.min(k + 1, route.length - 1)];
  const moving = a[0] !== b[0] || a[1] !== b[1];
  return {
    r: a[0] + (b[0] - a[0]) * (moving ? f : 0),
    c: a[1] + (b[1] - a[1]) * (moving ? f : 0),
    heading: moving ? Math.atan2(b[1] - a[1], b[0] - a[0]) : null,
  };
}

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function alpha(hex, a) {
  const [r, g, b] = rgb(hex);
  return `rgba(${r},${g},${b},${a})`;
}
// Darken (amount < 0) or lighten (amount > 0) a hex color.
function shade(hex, amount) {
  const f = (v) => Math.round(amount < 0 ? v * (1 + amount) : v + (255 - v) * amount);
  const [r, g, b] = rgb(hex);
  return `rgb(${f(r)},${f(g)},${f(b)})`;
}

function hash(r, c) {
  let h = (r * 73856093) ^ (c * 19349663);
  h = Math.imul(h ^ (h >>> 13), 0x5bd1e995);
  return (h ^ (h >>> 15)) >>> 0;
}

const PAPER = "#fdfdfb";
const GRID = "#e7eaef";
const GRID_MAJOR = "#d2d7df";
const DOT = "#b9c0cb";
const SHADOW = "rgba(31,41,55,0.16)";
const SHADOW_SOFT = "rgba(31,41,55,0.07)";
const EDGE = "rgba(17,24,39,0.22)";

// Rack colors, matched to the 3D racking.
const RACK_DECK = "#e8edf4";
const RACK_FRAME = "#1f4f99";
const RACK_BEAM = "#f76707";
const BIN_COLORS = ["#c99a62", "#d6ae78", "#b98853", "#3b6fb6", "#64748b", "#cfa36c"];

const CARDBOARD = "#d9a96b";
const CARDBOARD_SIDE = "#a8743d";
const WOOD = "#c8955a";
const WOOD_SIDE = "#8e5f2f";

export class Map2D {
  constructor(canvas, { onCellClick = null, onCellHover = null, padding = 26, rulers = true, labels = true } = {}) {
    this.canvas = canvas;
    this.padding = padding;
    this.rulers = rulers;
    this.labels = labels;
    this.geometry = null;
    new ResizeObserver(() => { this.sized = false; }).observe(canvas);

    if (onCellClick || onCellHover) {
      const cellAt = (event) => {
        if (!this.geometry) return null;
        const rect = canvas.getBoundingClientRect();
        const { ox, oy, s, rows, cols } = this.geometry;
        const c = Math.floor((event.clientX - rect.left - ox) / s);
        const r = Math.floor((event.clientY - rect.top - oy) / s);
        return r >= 0 && c >= 0 && r < rows && c < cols ? [r, c] : null;
      };
      canvas.addEventListener("pointermove", (e) => onCellHover?.(cellAt(e)));
      canvas.addEventListener("pointerleave", () => onCellHover?.(null));
      canvas.addEventListener("pointerdown", (e) => {
        const cell = cellAt(e);
        if (cell && onCellClick) onCellClick(cell[0], cell[1], e.button === 2 ? "erase" : "place");
      });
      canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    }
  }

  _size() {
    const ratio = window.devicePixelRatio || 1;
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    if (!this.sized || this.canvas.width !== Math.round(w * ratio)) {
      this.canvas.width = Math.round(w * ratio);
      this.canvas.height = Math.round(h * ratio);
      this.sized = true;
    }
    const g = this.canvas.getContext("2d");
    g.setTransform(ratio, 0, 0, ratio, 0, 0);
    return { g, w, h };
  }

  draw(m) {
    const { g, w, h } = this._size();
    if (!w || !h) return;
    g.clearRect(0, 0, w, h);
    g.lineCap = "butt";
    g.lineJoin = "miter";
    g.setLineDash([]);

    let s, ox, oy;
    if (m.focus) {
      // Follow camera: zoom in around the followed robot, but never scroll
      // past the edge of the floor when the floor is larger than the view.
      s = Math.min(w, h) / m.focus.span;
      const W = s * m.cols, H = s * m.rows;
      ox = w / 2 - (m.focus.c + 0.5) * s;
      oy = h / 2 - (m.focus.r + 0.5) * s;
      const margin = s * 0.6;
      ox = W + margin * 2 <= w ? (w - W) / 2 : Math.min(margin, Math.max(w - W - margin, ox));
      oy = H + margin * 2 <= h ? (h - H) / 2 : Math.min(margin, Math.max(h - H - margin, oy));
    } else {
      const pad = this.padding;
      s = Math.max(2, Math.min((w - pad * 2) / m.cols, (h - pad * 2) / m.rows));
      ox = Math.round((w - s * m.cols) / 2);
      oy = Math.round((h - s * m.rows) / 2);
    }
    this.geometry = { ox, oy, s, rows: m.rows, cols: m.cols };
    const X = (c) => ox + c * s;
    const Y = (r) => oy + r * s;
    const cx = (c) => ox + (c + 0.5) * s;
    const cy = (r) => oy + (r + 0.5) * s;
    const ctx = { g, s, X, Y, cx, cy, detail: s >= 10, lip: Math.max(1, Math.min(6, s * 0.1)), m };

    this._paper(g, m, ox, oy, s, X, Y, cx, cy, !m.focus);

    // Explored cells, shaded by visit order.
    if (m.explored && m.explored.count > 0) {
      const { cells, count, color } = m.explored;
      const n = Math.min(count, cells.length);
      const inset = s >= 8 ? 1 : 0;
      for (let i = 0; i < n; i++) {
        const [r, c] = cells[i];
        g.fillStyle = alpha(color, 0.12 + 0.3 * (i / Math.max(1, cells.length - 1)));
        g.fillRect(X(c) + inset, Y(r) + inset, s - inset * 2, s - inset * 2);
      }
      if (n < cells.length) {
        g.fillStyle = alpha(color, 0.75);
        for (let i = Math.max(0, n - 6); i < n; i++) g.fillRect(X(cells[i][1]) + inset, Y(cells[i][0]) + inset, s - inset * 2, s - inset * 2);
      }
    }

    // Robot home pads: floor markings.
    (m.homes || []).forEach(([r, c], i) => this._homePad(r, c, m.robotColors[i], i, ctx));

    // Collected pickups leave a faint outline.
    for (const p of m.pickups) {
      if (!p.done) continue;
      g.strokeStyle = alpha(COLORS.pickup, 0.45);
      g.setLineDash([3, 3]);
      g.lineWidth = 1;
      const size = s * 0.56;
      g.strokeRect(cx(p.c) - size / 2 + 0.5, cy(p.r) - size / 2 + 0.5, size - 1, size - 1);
      g.setLineDash([]);
    }

    // Routes and the search path.
    const drawLine = (cells, color, width, dash = null) => {
      if (!cells || cells.length < 2) return;
      g.strokeStyle = color;
      g.lineWidth = width;
      g.lineCap = "round";
      g.lineJoin = "round";
      if (dash) g.setLineDash(dash);
      g.beginPath();
      cells.forEach(([r, c], i) => (i ? g.lineTo(cx(c), cy(r)) : g.moveTo(cx(c), cy(r))));
      g.stroke();
      g.setLineDash([]);
      g.lineCap = "butt";
      g.lineJoin = "miter";
    };
    for (const route of m.routes || []) {
      drawLine(route.cells, alpha(route.color, route.faded ? 0.3 : 0.8), Math.max(1.5, s * 0.12), route.faded ? [4, 4] : null);
      if (!route.faded && s >= 12) this._arrows(g, route.cells, cx, cy, s, route.color);
    }
    if (m.path) drawLine(m.path.cells, m.path.color, Math.max(2, s * 0.2));

    // Raised objects, back rows first.
    const items = [];
    for (const [k, spec] of m.cells) {
      const [r, c] = k.split(",").map(Number);
      items.push({ r, c, kind: spec.type === "shelf" ? "shelf" : spec.variant || "crate", order: r });
    }
    for (const p of m.pickups) if (!p.done) items.push({ ...p, kind: "pickup", order: p.r });
    if (m.goal) items.push({ r: m.goal[0], c: m.goal[1], kind: "goal", order: m.goal[0] + 0.1 });
    (m.robots || []).forEach((robot, i) => items.push({ ...robot, kind: "robot", order: robot.r + 0.2, followed: i === m.followed }));
    items.sort((a, b) => a.order - b.order);

    // All shadows in one pass so none falls on top of an object.
    g.fillStyle = SHADOW_SOFT;
    g.beginPath();
    for (const it of items) this._shadowPath(g, it, ctx, 1.9);
    g.fill();
    g.fillStyle = SHADOW;
    g.beginPath();
    for (const it of items) this._shadowPath(g, it, ctx, 1);
    g.fill();

    for (const it of items) {
      switch (it.kind) {
        case "shelf": this._shelf(it, ctx); break;
        case "pickup": this._pickup(it, ctx); break;
        case "robot": this._robot(it, ctx); break;
        case "goal": this._goal(it, ctx); break;
        case "cone": this._cone(it, ctx); break;
        case "barrier": this._barrier(it, ctx); break;
        case "pallet": this._pallet(it, ctx); break;
        default: this._crate(it, ctx);
      }
    }

    if (m.hover) {
      const [r, c] = m.hover.cell;
      g.fillStyle = alpha(m.hover.color, 0.14);
      g.fillRect(X(c), Y(r), s, s);
      g.strokeStyle = m.hover.color;
      g.lineWidth = 2;
      g.strokeRect(X(c) + 1, Y(r) + 1, s - 2, s - 2);
    }
  }

  // ---------- floor ----------
  _paper(g, m, ox, oy, s, X, Y, cx, cy, rulers) {
    const W = s * m.cols, H = s * m.rows;
    g.save();
    g.shadowColor = "rgba(31,41,55,0.12)";
    g.shadowBlur = 16;
    g.shadowOffsetY = 4;
    g.fillStyle = PAPER;
    g.fillRect(ox, oy, W, H);
    g.restore();

    if (s >= 5) {
      g.lineWidth = 1;
      for (const major of [false, true]) {
        g.strokeStyle = major ? GRID_MAJOR : GRID;
        g.beginPath();
        for (let r = 1; r < m.rows; r++) {
          if ((r % 5 === 0) !== major) continue;
          const y = Math.round(Y(r)) + 0.5;
          g.moveTo(ox, y); g.lineTo(ox + W, y);
        }
        for (let c = 1; c < m.cols; c++) {
          if ((c % 5 === 0) !== major) continue;
          const x = Math.round(X(c)) + 0.5;
          g.moveTo(x, oy); g.lineTo(x, oy + H);
        }
        g.stroke();
      }
      // Dots where lines cross, like dotted engineering paper.
      if (s >= 12) {
        const d = Math.min(1.7, s * 0.05);
        g.fillStyle = DOT;
        g.beginPath();
        for (let r = 1; r < m.rows; r++) {
          for (let c = 1; c < m.cols; c++) {
            const x = Math.round(X(c)) + 0.5, y = Math.round(Y(r)) + 0.5;
            g.moveTo(x + d, y);
            g.arc(x, y, d, 0, Math.PI * 2);
          }
        }
        g.fill();
      }
    }
    g.strokeStyle = COLORS.borderStrong;
    g.lineWidth = 1;
    g.strokeRect(Math.round(ox) + 0.5, Math.round(oy) + 0.5, Math.round(W) - 1, Math.round(H) - 1);

    if (rulers && this.rulers && s >= 8) {
      g.fillStyle = COLORS.faint;
      g.font = "11px Segoe UI, system-ui, sans-serif";
      g.textAlign = "center";
      g.textBaseline = "bottom";
      for (let c = 0; c < m.cols; c += 5) g.fillText(String(c), cx(c), oy - 5);
      g.textAlign = "right";
      g.textBaseline = "middle";
      for (let r = 0; r < m.rows; r += 5) g.fillText(String(r), ox - 6, cy(r));
    }
  }

  _homePad(r, c, color, i, { g, s, X, Y, cx, cy }) {
    const x = X(c) + s * 0.08, y = Y(r) + s * 0.08, w = s * 0.84;
    g.fillStyle = alpha(color, 0.1);
    g.beginPath(); g.roundRect(x, y, w, w, s * 0.12); g.fill();
    g.strokeStyle = alpha(color, 0.85);
    g.lineWidth = Math.max(1, s * 0.05);
    g.setLineDash([Math.max(2, s * 0.12), Math.max(2, s * 0.08)]);
    g.stroke();
    g.setLineDash([]);
    if (s >= 18) {
      g.fillStyle = alpha(color, 0.8);
      g.font = `700 ${Math.round(s * 0.2)}px Segoe UI, system-ui, sans-serif`;
      g.textAlign = "center";
      g.textBaseline = "alphabetic";
      g.fillText("HOME " + (i + 1), cx(c), Y(r) + s * 0.86);
    }
  }

  // ---------- shared shapes ----------
  // Floor rectangle an object covers (its top face; the thickness edge sits below it).
  _rect(it, { s, X, Y, cx, cy, lip }) {
    const x = X(it.c), y = Y(it.r);
    switch (it.kind) {
      case "shelf": return null;
      case "pickup": return [cx(it.c) - s * 0.3, cy(it.r) - s * 0.3, s * 0.6, s * 0.56 - lip, s * 0.08];
      case "barrier": return [x + s * 0.05, y + s * 0.36, s * 0.9, s * 0.26 - lip * 0.6, s * 0.06];
      case "pallet": return [x + s * 0.08, y + s * 0.08, s * 0.84, s * 0.84 - lip * 0.6, s * 0.06];
      case "cone": return [x + s * 0.18, y + s * 0.18, s * 0.64, s * 0.64 - lip * 0.6, s * 0.14];
      case "robot": return null;
      case "goal": return null;
      default: return [x + s * 0.1, y + s * 0.1, s * 0.8, s * 0.8 - lip, s * 0.08];
    }
  }

  _shadowPath(g, it, ctx, spread) {
    const { s, lip } = ctx;
    const dx = lip * 0.7 * spread, dy = lip * 1.3 * spread;
    if (it.kind === "goal") return;
    if (it.kind === "robot") {
      const size = s * 0.76, x = ctx.cx(it.c) - size / 2 + dx, y = ctx.cy(it.r) - size / 2 + dy;
      g.roundRect(x - (spread - 1) * 2, y - (spread - 1) * 2, size + (spread - 1) * 4, size + (spread - 1) * 4, s * 0.2);
      return;
    }
    if (it.kind === "shelf") {
      const b = this._shelfBox(it, ctx);
      g.rect(b.x + dx, b.y + dy, b.w, b.h + lip);
      return;
    }
    const [x, y, w, h, r] = this._rect(it, ctx);
    const grow = (spread - 1) * 2;
    g.roundRect(x + dx - grow, y + dy - grow, w + grow * 2, h + lip + grow * 2, r);
  }

  // A raised rounded block: darker side edge below, lit top face, fine outline.
  _token(g, x, y, w, h, r, lip, top, side, { outline = EDGE, gloss = true } = {}) {
    g.fillStyle = side;
    g.beginPath(); g.roundRect(x, y + lip, w, h, r); g.fill();
    if (gloss) {
      const grad = g.createLinearGradient(0, y, 0, y + h);
      grad.addColorStop(0, shade(top, 0.14));
      grad.addColorStop(1, top);
      g.fillStyle = grad;
    } else {
      g.fillStyle = top;
    }
    g.beginPath(); g.roundRect(x, y, w, h, r); g.fill();
    if (outline) {
      g.strokeStyle = outline;
      g.lineWidth = 1;
      g.beginPath(); g.roundRect(x + 0.5, y + 0.5, w - 1, h + lip - 1, r); g.stroke();
    }
  }

  // ---------- shelves ----------
  _isShelf(r, c, m) {
    return m.cells.get(`${r},${c}`)?.type === "shelf";
  }

  // Shelves join their neighbors into continuous racks.
  _shelfBox(it, { s, X, Y, lip, m }) {
    const n = {
      up: this._isShelf(it.r - 1, it.c, m), down: this._isShelf(it.r + 1, it.c, m),
      left: this._isShelf(it.r, it.c - 1, m), right: this._isShelf(it.r, it.c + 1, m),
    };
    const inset = s * 0.08;
    const x = X(it.c) + (n.left ? 0 : inset);
    const y = Y(it.r) + (n.up ? 0 : inset);
    const w = X(it.c + 1) - (n.right ? 0 : inset) - x;
    const h = Y(it.r + 1) - (n.down ? 0 : inset + lip) - y;
    return { x, y, w, h, n };
  }

  _shelf(it, ctx) {
    const { g, s, lip, detail, X, Y } = ctx;
    const { x, y, w, h, n } = this._shelfBox(it, ctx);
    const rad = s * 0.08;
    const radii = [
      !n.up && !n.left ? rad : 0, !n.up && !n.right ? rad : 0,
      !n.down && !n.right ? rad : 0, !n.down && !n.left ? rad : 0,
    ];
    // Thickness edge only on the open bottom of a rack.
    if (!n.down) {
      g.fillStyle = shade(RACK_FRAME, -0.2);
      g.beginPath(); g.roundRect(x, y + lip, w, h, radii); g.fill();
    }
    g.fillStyle = RACK_DECK;
    g.beginPath(); g.roundRect(x, y, w, h, radii); g.fill();

    // Frame on the open sides.
    const fw = Math.max(1, s * 0.07);
    g.fillStyle = RACK_FRAME;
    if (!n.up) g.fillRect(x, y, w, fw);
    if (!n.down) g.fillRect(x, y + h - fw, w, fw);
    if (!n.left) g.fillRect(x, y, fw, h);
    if (!n.right) g.fillRect(x + w - fw, y, fw, h);
    // Orange beam between bays along the rack.
    if (detail) {
      g.fillStyle = RACK_BEAM;
      const bw = Math.max(1, s * 0.035);
      if (n.down) g.fillRect(x + fw, Y(it.r + 1) - bw / 2, w - fw * 2 * (n.left || n.right ? 0.5 : 1), bw);
      if (n.right && !n.down && !n.up) g.fillRect(X(it.c + 1) - bw / 2, y + fw, bw, h - fw * 2);
    }

    // One bin per bay: cardboard box or blue/grey tote.
    if (s >= 6) {
      const hv = hash(it.r, it.c);
      const color = BIN_COLORS[hv % BIN_COLORS.length];
      const cell = s * 0.6;
      const bx = X(it.c) + (s - cell) / 2;
      const by = Y(it.r) + (s - cell) / 2 - (n.down ? 0 : lip / 2);
      const bl = Math.max(1, lip * 0.6);
      this._token(g, bx, by, cell, cell - bl, s * 0.05, bl, color, shade(color, -0.3), { outline: detail ? "rgba(17,24,39,0.18)" : null, gloss: detail });
      if (detail && color !== "#3b6fb6" && color !== "#64748b") {
        g.fillStyle = "rgba(255,248,230,0.7)";
        g.fillRect(bx + cell / 2 - s * 0.03, by, s * 0.06, cell - bl);
      } else if (detail) {
        g.strokeStyle = "rgba(255,255,255,0.45)";
        g.lineWidth = 1;
        g.strokeRect(bx + s * 0.08 + 0.5, by + s * 0.08 + 0.5, cell - s * 0.16 - 1, cell - bl - s * 0.16 - 1);
      }
    }
  }

  // ---------- obstacles ----------
  _crate(it, ctx) {
    const { g, s, lip, detail } = ctx;
    const [x, y, w, h, r] = this._rect(it, ctx);
    this._token(g, x, y, w, h, r, lip, WOOD, WOOD_SIDE);
    if (!detail) return;
    // Plank frame and cross brace, the way a crate lid looks from above.
    const f = s * 0.1;
    g.strokeStyle = "rgba(94,58,24,0.55)";
    g.lineWidth = Math.max(1, s * 0.035);
    g.strokeRect(x + f, y + f, w - f * 2, h - f * 2);
    g.beginPath();
    g.moveTo(x + f, y + f); g.lineTo(x + w - f, y + h - f);
    g.moveTo(x + w - f, y + f); g.lineTo(x + f, y + h - f);
    g.stroke();
    // Hazard tag.
    const t = s * 0.2, tx = x + w - t - s * 0.04, ty = y + s * 0.04;
    g.fillStyle = "#facc15";
    g.beginPath(); g.moveTo(tx + t / 2, ty); g.lineTo(tx + t, ty + t * 0.86); g.lineTo(tx, ty + t * 0.86); g.closePath(); g.fill();
    g.fillStyle = "#111827";
    g.fillRect(tx + t / 2 - 0.6, ty + t * 0.3, 1.2, t * 0.32);
  }

  _pallet(it, ctx) {
    const { g, s, lip, detail } = ctx;
    const [x, y, w, h, r] = this._rect(it, ctx);
    const l = lip * 0.6;
    this._token(g, x, y, w, h, r, l, "#7a5230", "#5c3c20", { gloss: false });
    // Deck slats with gaps between them.
    const slats = detail ? 5 : 3;
    const gap = Math.max(1, s * 0.04);
    const sh = (h - gap * (slats + 1)) / slats;
    for (let i = 0; i < slats; i++) {
      const sy = y + gap + i * (sh + gap);
      const grad = g.createLinearGradient(0, sy, 0, sy + sh);
      grad.addColorStop(0, "#d9b47e");
      grad.addColorStop(1, "#c39a63");
      g.fillStyle = grad;
      g.fillRect(x + gap, sy, w - gap * 2, sh);
    }
    if (detail) {
      g.fillStyle = "rgba(94,58,24,0.45)";
      for (const fx of [0.12, 0.5, 0.88]) {
        for (let i = 0; i < slats; i++) g.beginPath(), g.arc(x + w * fx, y + gap + i * (sh + gap) + sh / 2, Math.max(0.8, s * 0.018), 0, Math.PI * 2), g.fill();
      }
    }
  }

  _cone(it, ctx) {
    const { g, s, lip, detail } = ctx;
    const [x, y, w, h, r] = this._rect(it, ctx);
    // Square rubber base, then the cone seen from above: rings narrowing to the tip.
    this._token(g, x, y, w, h, r, lip * 0.6, "#ea580c", "#9a3412");
    const ccx = x + w / 2, ccy = y + h / 2;
    const R = w * 0.36;
    const grad = g.createRadialGradient(ccx - R * 0.35, ccy - R * 0.35, R * 0.1, ccx, ccy, R);
    grad.addColorStop(0, "#fdba74");
    grad.addColorStop(1, "#f97316");
    g.fillStyle = grad;
    g.beginPath(); g.arc(ccx, ccy, R, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "rgba(154,52,18,0.5)";
    g.lineWidth = 1;
    g.stroke();
    if (detail) {
      g.strokeStyle = "#f8fafc";
      g.lineWidth = Math.max(1.5, R * 0.22);
      g.beginPath(); g.arc(ccx, ccy, R * 0.6, 0, Math.PI * 2); g.stroke();
    }
    g.fillStyle = "#c2410c";
    g.beginPath(); g.arc(ccx, ccy, Math.max(1, R * 0.2), 0, Math.PI * 2); g.fill();
  }

  _barrier(it, ctx) {
    const { g, s, lip, detail } = ctx;
    const [x, y, w, h, r] = this._rect(it, ctx);
    const l = lip * 0.8;
    g.fillStyle = "#374151";
    g.beginPath(); g.roundRect(x, y + l, w, h, r); g.fill();
    g.save();
    g.beginPath(); g.roundRect(x, y, w, h, r); g.clip();
    g.fillStyle = "#facc15";
    g.fillRect(x, y, w, h);
    g.fillStyle = "#1f2937";
    const step = Math.max(3, s * 0.13);
    for (let k = -h; k < w; k += step * 2) {
      g.beginPath();
      g.moveTo(x + k, y + h); g.lineTo(x + k + step, y + h);
      g.lineTo(x + k + step + h, y); g.lineTo(x + k + h, y);
      g.closePath(); g.fill();
    }
    g.restore();
    g.strokeStyle = EDGE;
    g.lineWidth = 1;
    g.beginPath(); g.roundRect(x + 0.5, y + 0.5, w - 1, h + l - 1, r); g.stroke();
    if (detail) {
      // Feet at both ends with warning lamps.
      for (const fx of [x + s * 0.08, x + w - s * 0.08]) {
        g.fillStyle = "#4b5563";
        g.fillRect(fx - s * 0.05, y - s * 0.12, s * 0.1, h + s * 0.24);
        g.fillStyle = "#ef4444";
        g.beginPath(); g.arc(fx, y + h / 2, s * 0.05, 0, Math.PI * 2); g.fill();
      }
    }
  }

  // ---------- pickups ----------
  _pickup(it, ctx) {
    const { g, s, lip, detail } = ctx;
    const [x, y, w, h, r] = this._rect(it, ctx);
    this._token(g, x, y, w, h, r, lip, CARDBOARD, CARDBOARD_SIDE);
    if (detail) {
      // Tape across the lid and a shipping label.
      g.fillStyle = "rgba(255,247,228,0.85)";
      g.fillRect(x + w / 2 - s * 0.035, y, s * 0.07, h);
      g.fillStyle = "#ffffff";
      g.fillRect(x + w * 0.1, y + h * 0.62, w * 0.28, h * 0.24);
      g.fillStyle = "rgba(17,24,39,0.5)";
      g.fillRect(x + w * 0.13, y + h * 0.68, w * 0.2, Math.max(0.8, s * 0.02));
      g.fillRect(x + w * 0.13, y + h * 0.76, w * 0.14, Math.max(0.8, s * 0.02));
    }
    // Which robot will collect it.
    if (it.ownerColor && s >= 8) {
      const d = Math.max(3, s * 0.11);
      g.fillStyle = it.ownerColor;
      g.strokeStyle = "#fff";
      g.lineWidth = Math.max(1, s * 0.04);
      g.beginPath(); g.arc(x + w - d * 0.3, y + d * 0.3, d, 0, Math.PI * 2); g.fill(); g.stroke();
    }
  }

  // ---------- robots ----------
  _robot(robot, ctx) {
    const { g, s, lip, detail, cx, cy } = ctx;
    const x = cx(robot.c), y = cy(robot.r);
    const size = s * 0.76, half = size / 2, rad = s * 0.18;
    const color = robot.color;

    if (robot.followed) {
      const t = (performance.now() % 1400) / 1400;
      g.strokeStyle = alpha(color, 0.7 * (1 - t));
      g.lineWidth = Math.max(1.5, s * 0.05);
      g.beginPath(); g.arc(x, y, half * (1.35 + t * 0.7), 0, Math.PI * 2); g.stroke();
      g.strokeStyle = alpha(color, 0.9);
      g.beginPath(); g.arc(x, y, half * 1.35, 0, Math.PI * 2); g.stroke();
    }

    if (s < 8) {
      g.fillStyle = color;
      g.beginPath(); g.arc(x, y, Math.max(2, half), 0, Math.PI * 2); g.fill();
      return;
    }

    // Thickness edge (does not rotate: it is the side facing the viewer).
    g.fillStyle = shade(color, -0.4);
    g.beginPath(); g.roundRect(x - half, y - half + lip, size, size, rad); g.fill();

    const heading = robot.heading ?? 0;
    g.save();
    g.translate(x, y);
    g.rotate(-heading); // local +y is the front of the robot
    // Wheels peeking out at the sides.
    g.fillStyle = "#111827";
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) g.fillRect(sx * half - (sx > 0 ? s * 0.04 : s * 0.06), sy * half * 0.45 - s * 0.08, s * 0.1, s * 0.16);
    // Body.
    const grad = g.createLinearGradient(0, -half, 0, half);
    grad.addColorStop(0, shade(color, 0.12));
    grad.addColorStop(1, shade(color, -0.08));
    g.fillStyle = grad;
    g.beginPath(); g.roundRect(-half, -half, size, size, rad); g.fill();
    // Light lid with the robot's color as a rim.
    const lid = size * 0.7;
    g.fillStyle = "#f5f7fa";
    g.beginPath(); g.roundRect(-lid / 2, -lid / 2 - size * 0.06, lid, lid, rad * 0.7); g.fill();
    // Front bumper with headlights.
    g.fillStyle = "#1f2937";
    g.beginPath(); g.roundRect(-half * 0.8, half - size * 0.14, size * 0.8, size * 0.1, size * 0.04); g.fill();
    if (detail) {
      g.fillStyle = "#bae6fd";
      for (const sx of [-1, 1]) { g.beginPath(); g.arc(sx * half * 0.5, half - size * 0.09, Math.max(1, s * 0.025), 0, Math.PI * 2); g.fill(); }
      // Lidar dome near the front of the lid.
      g.fillStyle = "#374151";
      g.beginPath(); g.arc(0, size * 0.14, size * 0.1, 0, Math.PI * 2); g.fill();
      g.fillStyle = alpha(color, 0.9);
      g.beginPath(); g.arc(0, size * 0.14, size * 0.045, 0, Math.PI * 2); g.fill();
      // Direction chevron on the lid.
      g.strokeStyle = alpha(color, 0.95);
      g.lineWidth = Math.max(1.5, s * 0.05);
      g.lineCap = "round";
      g.lineJoin = "round";
      g.beginPath();
      g.moveTo(-size * 0.14, -size * 0.2); g.lineTo(0, -size * 0.08); g.lineTo(size * 0.14, -size * 0.2);
      g.stroke();
      g.lineCap = "butt";
      g.lineJoin = "miter";
    }
    g.restore();
    g.strokeStyle = EDGE;
    g.lineWidth = 1;
    g.beginPath(); g.roundRect(x - half + 0.5, y - half + 0.5, size - 1, size + lip - 1, rad); g.stroke();

    // Packages it is carrying, stacked on the lid.
    const cargo = Math.min(robot.cargo || 0, 4);
    for (let i = 0; i < cargo; i++) {
      const bw = size * 0.38, bh = size * 0.3, bl = Math.max(1, lip * 0.6);
      const bx = x - bw / 2 + (i % 2 ? size * 0.06 : -size * 0.06), by = y - bh / 2 - size * 0.08 - i * bl * 1.6;
      this._token(g, bx, by, bw, bh, s * 0.03, bl, CARDBOARD, CARDBOARD_SIDE);
      g.fillStyle = "rgba(255,247,228,0.85)";
      g.fillRect(bx + bw / 2 - 0.75, by, 1.5, bh);
    }

    if (this.labels && s >= 14 && robot.label) {
      const top = y - half - 4;
      g.font = "600 11px Segoe UI, system-ui, sans-serif";
      const tw = g.measureText(robot.label).width + 10;
      g.fillStyle = color;
      g.beginPath(); g.roundRect(x - tw / 2, top - 16, tw, 16, 8); g.fill();
      g.fillStyle = "#fff";
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText(robot.label, x, top - 7.5);
    }
  }

  // Search goal: a target marker with a flag.
  _goal(it, { g, s, cx, cy }) {
    const x = cx(it.c), y = cy(it.r);
    g.strokeStyle = COLORS.text;
    g.lineWidth = Math.max(1.5, s * 0.06);
    g.beginPath(); g.arc(x, y, s * 0.32, 0, Math.PI * 2); g.stroke();
    g.fillStyle = COLORS.path;
    g.beginPath(); g.arc(x, y, s * 0.14, 0, Math.PI * 2); g.fill();
  }

  _arrows(g, cells, cx, cy, s, color) {
    g.fillStyle = "#fff";
    g.strokeStyle = color;
    g.lineWidth = 1;
    for (let i = 2; i < cells.length - 1; i += 4) {
      const [r0, c0] = cells[i];
      const [r1, c1] = cells[i + 1];
      if (r0 === r1 && c0 === c1) continue;
      const x = (cx(c0) + cx(c1)) / 2, y = (cy(r0) + cy(r1)) / 2;
      const dx = c1 - c0, dy = r1 - r0, a = s * 0.11;
      g.beginPath();
      g.moveTo(x + dx * a, y + dy * a);
      g.lineTo(x - dx * a - dy * a, y - dy * a + dx * a);
      g.lineTo(x - dx * a + dy * a, y - dy * a - dx * a);
      g.closePath();
      g.fill();
    }
  }
}
