// Right-hand metrics, tour costs, pick order, validation, banner and the decision log.
import { rcStr } from "./api.js";
import { $, S } from "./store.js";

const NAMES = { fixed: "Fixed", nn: "NN", "2opt": "NN+2-opt", optimal: "Optimal" };
let bannerTimer = null;

export function banner(level, text, sticky = false) {
  const b = $("#banner");
  if (!text) { b.classList.add("hidden"); return; }
  b.className = `banner ${level}`;
  b.textContent = text;
  clearTimeout(bannerTimer);
  if (!sticky) bannerTimer = setTimeout(() => b.classList.add("hidden"), level === "error" ? 9000 : 5000);
}

export function renderMetrics() {
  const s = S.sim, L = S.L;
  const rows = s ? [
    ["Tick", s.tick], ["State", `<span class="state-pill state-${s.state}">${s.state}</span>`],
    ["Position", rcStr(L, s.pos)], ["Target", s.target],
    ["Distance", s.distance], ["Picked", `${s.picked} / ${s.reachable}` + (s.total > s.reachable ? ` <span class="dim">(${s.total - s.reachable} unr.)</span>` : "")],
    ["Replans", s.replans], ["Nodes expanded", s.nodes_expanded_total], ["Detour extra", s.extra_distance],
  ] : [
    ["Grid", `${L.rows} × ${L.cols}`], ["Products", L.products.length], ["Start", rcStr(L, L.start)],
    ["Station", rcStr(L, L.station)], ["Events", L.events.length], ["State", '<span class="state-pill">IDLE</span>'],
  ];
  $("#metrics").innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
}

export function renderTourCosts() {
  const src = S.plan ? S.plan.comparison : S.preview ? S.preview.results : [];
  const chosen = $("#strategy").value;
  if (!src || !src.length) { $("#tour-costs").innerHTML = '<span class="dim">—</span>'; return; }
  const max = Math.max(...src.map((t) => t.cost || 0), 1);
  let html = src.map((t) => `<div class="tc-row ${t.strategy === chosen ? "chosen" : ""}"><span>${NAMES[t.strategy]}</span>
    <span class="tc-bar"><i style="width:${(100 * (t.cost || 0)) / max}%"></i></span><b>${t.cost ?? "—"}</b></div>`).join("");
  const f = src.find((t) => t.strategy === "fixed"), b = src.find((t) => t.strategy === "2opt"), o = src.find((t) => t.strategy === "optimal");
  if (f && b && f.cost) html += `<div class="dim">2-opt saves ${(100 * (1 - b.cost / f.cost)).toFixed(1)}% vs fixed` +
    (o && o.cost ? `, gap to optimal ${(100 * (b.cost / o.cost - 1)).toFixed(1)}%` : "") + "</div>";
  if (S.preview && !S.preview.held_karp_enabled) html += '<div class="dim" title="Held-Karp is O(2^k·k²) — exponential growth">Optimal disabled for k &gt; 12</div>';
  $("#tour-costs").innerHTML = html;
}

export function orderLabels() {
  // remaining (or planned) visiting order, for the order-number badges and the pick-order panel
  if (S.sim) return S.sim.tour_queue;
  if (S.preview && S.preview.chosen) return S.preview.chosen.labels.slice(1, -1);
  return [];
}

export function renderPickOrder() {
  const el = $("#pick-order");
  if (S.sim && S.plan && S.plan.chosen) {
    const s = S.sim, st = Object.fromEntries(s.products.map((p) => [p.label, p.status]));
    const planned = S.plan.chosen.labels.slice(1, -1);
    const seen = new Set(planned), extra = s.products.map((p) => p.label).filter((l) => !seen.has(l));
    const cur = s.target.startsWith("product ") ? s.target.slice(8) : null;
    const tok = (l) => `<span class="tok ${st[l] === "PICKED" ? "picked" : st[l] === "UNREACHABLE" ? "unreach" : ""} ${l === cur ? "cur" : ""}">${l}</span>`;
    el.innerHTML = ["Start", ...planned.map(tok), ...extra.map(tok), "H"].join(" → ");
    if (s.tour_queue.length && (s.replans || s.products.some((p) => p.status === "UNREACHABLE")))
      el.innerHTML += `<div class="dim">current plan: ${[cur, ...s.tour_queue].filter(Boolean).join("→")}→H</div>`;
  } else {
    const o = orderLabels();
    el.innerHTML = o.length ? ["Start", ...o.map((l) => `<span class="tok">${l}</span>`), "H"].join(" → ") : '<span class="dim">no products</span>';
  }
}

export function renderValidation() {
  const v = S.validation, el = $("#validation");
  if (!v) { el.innerHTML = ""; return; }
  let html = v.errors.map((e) => `<div class="err">✖ ${e}</div>`).join("") + v.warnings.map((w) => `<div class="warn">⚠ ${w}</div>`).join("");
  if (v.ok && !v.warnings.length) html = '<div class="ok">✔ Layout valid — all products reachable</div>';
  el.innerHTML = html;
}

// ---------- decision log ----------
const MAX_LOG = 4000;
export function clearLog() { $("#log").innerHTML = ""; }

export function appendLog(entries) {
  if (!entries || !entries.length) return;
  const box = $("#log"), frag = document.createDocumentFragment();
  for (const e of entries) {
    const d = document.createElement("div");
    d.className = `le ${e.phase} ${e.level}`;
    d.innerHTML = `<span class="t">t=${e.tick}</span><span class="ph">${e.phase}</span><span><span class="rb ${e.rule}">${e.rule}</span></span><span class="m"></span>`;
    d.lastChild.textContent = e.message;
    frag.appendChild(d);
  }
  box.appendChild(frag);
  while (box.childElementCount > MAX_LOG) box.removeChild(box.firstChild);
  if ($("#autoscroll").checked) box.scrollTop = box.scrollHeight;
}

export function renderAll() {
  renderMetrics(); renderTourCosts(); renderPickOrder(); renderValidation();
}
