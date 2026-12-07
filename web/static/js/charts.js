// Small canvas charts (bar and line) for the benchmark and compare tabs.

const AXIS = "#c9ced6";
const GRID = "#eceef2";
const TEXT = "#5e6877";

function setup(canvas) {
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const g = canvas.getContext("2d");
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, width, height);
  g.font = "11px Segoe UI, system-ui, sans-serif";
  return { g, width, height };
}

function niceMax(value) {
  if (value <= 0) return 1;
  const exp = Math.pow(10, Math.floor(Math.log10(value)));
  for (const step of [1, 2, 2.5, 5, 10]) if (step * exp >= value) return step * exp;
  return 10 * exp;
}

function format(value) {
  if (value >= 1000) return (value / 1000).toFixed(value >= 10000 ? 0 : 1) + "k";
  if (value >= 10) return String(Math.round(value));
  return String(Math.round(value * 100) / 100);
}

// bars: [{ label, value, color }]
export function barChart(canvas, bars, { unit = "" } = {}) {
  const { g, width, height } = setup(canvas);
  const pad = { l: 40, r: 10, t: 14, b: 24 };
  const max = niceMax(Math.max(...bars.map((b) => b.value || 0)));
  const plotH = height - pad.t - pad.b;
  const plotW = width - pad.l - pad.r;

  g.textAlign = "right";
  g.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + plotH - (plotH * i) / 4;
    g.strokeStyle = GRID;
    g.beginPath(); g.moveTo(pad.l, y); g.lineTo(width - pad.r, y); g.stroke();
    g.fillStyle = TEXT;
    g.fillText(format((max * i) / 4), pad.l - 6, y);
  }

  const slot = plotW / bars.length;
  const barW = Math.min(46, slot * 0.56);
  bars.forEach((bar, i) => {
    const x = pad.l + slot * i + (slot - barW) / 2;
    const h = ((bar.value || 0) / max) * plotH;
    const y = pad.t + plotH - h;
    g.fillStyle = bar.color;
    roundRect(g, x, y, barW, h, 2);
    g.fill();
    g.fillStyle = "#1b2230";
    g.textAlign = "center";
    g.textBaseline = "bottom";
    g.fillText(format(bar.value || 0) + unit, x + barW / 2, y - 2);
    g.fillStyle = TEXT;
    g.textBaseline = "top";
    g.fillText(bar.label, x + barW / 2, height - pad.b + 6);
  });
}

// series: [{ label, color, points: [[x, y], ...] }]
export function lineChart(canvas, series, { xLabel = "", yLabel = "" } = {}) {
  const { g, width, height } = setup(canvas);
  const pad = { l: 44, r: 12, t: 12, b: 30 };
  const xs = series.flatMap((s) => s.points.map((p) => p[0]));
  const ys = series.flatMap((s) => s.points.map((p) => p[1]));
  if (!xs.length) return;
  const xMax = Math.max(...xs);
  const yMax = niceMax(Math.max(...ys));
  const plotW = width - pad.l - pad.r;
  const plotH = height - pad.t - pad.b;
  const px = (x) => pad.l + (x / xMax) * plotW;
  const py = (y) => pad.t + plotH - (y / yMax) * plotH;

  g.textAlign = "right";
  g.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + plotH - (plotH * i) / 4;
    g.strokeStyle = GRID;
    g.beginPath(); g.moveTo(pad.l, y); g.lineTo(width - pad.r, y); g.stroke();
    g.fillStyle = TEXT;
    g.fillText(format((yMax * i) / 4), pad.l - 6, y);
  }
  g.strokeStyle = AXIS;
  g.beginPath(); g.moveTo(pad.l, pad.t); g.lineTo(pad.l, pad.t + plotH); g.lineTo(width - pad.r, pad.t + plotH); g.stroke();

  const ticks = [...new Set(xs)].sort((a, b) => a - b);
  g.textAlign = "center";
  g.textBaseline = "top";
  g.fillStyle = TEXT;
  for (const x of ticks) g.fillText(format(x), px(x), pad.t + plotH + 5);
  if (xLabel) g.fillText(xLabel, pad.l + plotW / 2, height - 12);
  if (yLabel) {
    g.save();
    g.translate(10, pad.t + plotH / 2);
    g.rotate(-Math.PI / 2);
    g.fillText(yLabel, 0, -4);
    g.restore();
  }

  for (const s of series) {
    g.strokeStyle = s.color;
    g.lineWidth = 2;
    g.beginPath();
    s.points.forEach(([x, y], i) => (i ? g.lineTo(px(x), py(y)) : g.moveTo(px(x), py(y))));
    g.stroke();
    g.fillStyle = s.color;
    for (const [x, y] of s.points) {
      g.beginPath(); g.arc(px(x), py(y), 3, 0, Math.PI * 2); g.fill();
    }
  }
  g.lineWidth = 1;
}

function roundRect(g, x, y, w, h, r) {
  r = Math.min(r, h / 2, w / 2);
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.lineTo(x + w, y + h);
  g.lineTo(x, y + h);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}
