// Thin API wrapper + layout conversions (JSON 2D arrays <-> flat client model).
//
// Two modes:
//  * server mode (run.bat / run.sh): HTTP requests to the Flask server.
//  * static mode (GitHub Pages, window.ROUTEWISE_STATIC): the SAME Python package (routewise/)
//    runs inside the browser with Pyodide, and requests go through Flask's test client.

const STATIC = !!window.ROUTEWISE_STATIC;
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/";
let pyReady = null;

function loadScript(src) {
  return new Promise((ok, fail) => {
    const s = document.createElement("script");
    s.src = src; s.onload = ok; s.onerror = () => fail(new Error(`could not load ${src}`));
    document.head.appendChild(s);
  });
}

function bootStatus(text) {
  let el = document.getElementById("boot");
  if (!el) {
    el = document.createElement("div");
    el.id = "boot";
    el.className = "boot";
    document.body.appendChild(el);
  }
  if (text === null) { el.remove(); return; }
  el.innerHTML = `<div class="boot-box"><div class="spinner"></div><b>Starting RouteWise-Agent</b><span>${text}</span></div>`;
}

function bootPython() {
  if (pyReady) return pyReady;
  pyReady = (async () => {
    bootStatus("Loading the Python runtime in your browser (first visit ≈ 10 s)…");
    await loadScript(PYODIDE + "pyodide.js");
    const py = await window.loadPyodide({ indexURL: PYODIDE });
    bootStatus("Installing Flask…");
    await py.loadPackage("micropip");
    await py.pyimport("micropip").install("flask");
    bootStatus("Loading the RouteWise algorithms…");
    const zip = await (await fetch("py/routewise.zip")).arrayBuffer();
    py.unpackArchive(zip, "zip", { extractDir: "/home/pyodide/app" });
    py.runPython(`
import sys, json
sys.path.insert(0, "/home/pyodide/app")
from routewise.api.server import app
_client = app.test_client()
def rw_call(method, path, body):
    r = _client.open(path, method=method, json=(json.loads(body) if body else None))
    return [r.status_code, r.get_data(as_text=True)]
`);
    bootStatus(null);
    return py;
  })().catch((e) => {
    bootStatus(`Could not start: ${e.message}. Check your internet connection and reload.`);
    throw e;
  });
  return pyReady;
}

async function apiStatic(path, body) {
  const py = await bootPython();
  const res = py.globals.get("rw_call")(body === undefined ? "GET" : "POST", path,
    body === undefined ? null : JSON.stringify(body));
  const [status, text] = res.toJs();
  res.destroy();
  let data;
  try { data = JSON.parse(text); } catch { data = { error: `HTTP ${status}` }; }
  if (status >= 400) throw new Error(data.error || `HTTP ${status}`);
  return data;
}

export async function api(path, body) {
  if (STATIC) return apiStatic(path, body);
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
