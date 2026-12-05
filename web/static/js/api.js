// Thin fetch wrapper + layout conversions (JSON 2D arrays <-> flat client model).

export async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const res = await fetch(path, opts);
  let data;
  try { data = await res.json(); } catch { data = { error: `HTTP ${res.status}` }; }
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

// Client layout model: flat arrays indexed by cell id = r*cols + c.
export function fromJson(j) {
  const rows = j.rows, cols = j.cols, n = rows * cols;
  const cells = new Array(n).fill(0), costs = new Array(n).fill(1);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    if (j.cells) cells[r * cols + c] = j.cells[r][c];
    if (j.costs) costs[r * cols + c] = j.costs[r][c];
  }
  const id = (p) => p[0] * cols + p[1];
  return {
    name: j.name || "", rows, cols, cells, costs,
    start: id(j.start), station: id(j.station || j.start),
    products: (j.products || []).map((p) => ({ label: p.label, cell: id(p.pos) })),
    events: (j.events || []).map((e) => ({ t: e.t, type: e.type, cell: id(e.pos) })),
  };
}

export function toJson(L) {
  const rc = (cid) => [Math.floor(cid / L.cols), cid % L.cols];
  const cells = [], costs = [];
  for (let r = 0; r < L.rows; r++) {
    cells.push(L.cells.slice(r * L.cols, (r + 1) * L.cols));
    costs.push(L.costs.slice(r * L.cols, (r + 1) * L.cols));
  }
  return {
    version: 1, name: L.name, rows: L.rows, cols: L.cols, cells, costs,
    start: rc(L.start), station: rc(L.station),
    products: L.products.map((p) => ({ label: p.label, pos: rc(p.cell) })),
    events: L.events.map((e) => ({ t: e.t, type: e.type, pos: rc(e.cell) })),
  };
}

export const rcStr = (L, cid) => `(${Math.floor(cid / L.cols)},${cid % L.cols})`;
