// Simulation playback: start / step / play / pause / reset / chaos, plus search animation.
import { api, toJson } from "./api.js";
import { appendLog, banner, clearLog, renderAll } from "./panels.js";
import { $, S, params, sleep } from "./store.js";

let lastBanner = "";

function applyState(st) {
  const prev = S.sim;
  S.sim = st;
  if (prev && prev.pos !== st.pos) {
    const dur = Math.min(450, 1000 / S.speed);
    S.robotAnim = { from: prev.pos, to: st.pos, t0: performance.now(), dur };
  } else if (!prev) {
    S.robotAnim = { from: st.pos, to: st.pos, t0: 0, dur: 1 };
  }
  const key = st.banner.level + st.banner.text;
  if (st.banner.text && key !== lastBanner) {
    banner(st.banner.level, st.banner.text, st.finished); // final outcome stays until the next run
    lastBanner = key;
  }
  renderAll();
}

async function animateSearch(sr) {
  // reveal the real expansion_order of the search that was just run
  S.heat = { order: sr.expansion_order, upto: 0, color: sr.kind === "replan" ? "251,146,60" : "56,189,248" };
  if (!($("#show-search").checked && S.playing)) { S.heat.upto = sr.expansion_order.length; return; }
  const total = sr.expansion_order.length, dur = Math.min(1400, 250 + total * 3), t0 = performance.now();
  while (S.heat && S.heat.order === sr.expansion_order) {
    const k = Math.min(1, (performance.now() - t0) / dur);
    S.heat.upto = Math.ceil(total * k);
    if (k >= 1) break;
    await sleep(16);
  }
}

async function handle(out) {
  if (out.log) appendLog(out.log);
  if (out.state) applyState(out.state);
  if (out.searches && out.searches.length) await animateSearch(out.searches[out.searches.length - 1]);
}

export function discardSim() {
  S.sim = null; S.simId = null; S.plan = null; S.heat = null; S.robotAnim = null;
  pause();
  lastBanner = "";
  renderAll();
}

export async function ensureSim() {
  if (S.simId) return true;
  try {
    S.busy = true;
    const out = await api("/api/sim/start", { layout: toJson(S.L), ...params() });
    S.simId = out.sim_id; S.plan = out.plan; S.sim = null;
    clearLog(); lastBanner = "";
    await handle(out);
    return true;
  } catch (e) {
    banner("error", e.message);
    pause();
    return false;
  } finally { S.busy = false; }
}

export async function step(n = 1, untilDecision = false) {
  if (!(await ensureSim())) return;
  if (S.sim && S.sim.finished) { pause(); return; }
  S.busy = true;
  try {
    await handle(await api("/api/sim/step", { sim_id: S.simId, n: untilDecision ? 2000 : n, until_decision: untilDecision }));
  } catch (e) {
    banner("error", e.message); pause();
  } finally { S.busy = false; }
  if (S.sim && S.sim.finished) pause();
}

export function pause() {
  S.playing = false;
  $("#btn-play").textContent = "▶";
}

export async function play() {
  if (S.playing) { pause(); return; }
  if (!(await ensureSim())) return;
  if (S.sim && S.sim.finished) return;
  S.playing = true;
  $("#btn-play").textContent = "❚❚";
  while (S.playing) {
    const t0 = performance.now();
    await step(S.speed > 30 ? 2 : 1);
    const wait = 1000 / S.speed - (performance.now() - t0);
    if (wait > 0) await sleep(wait);
  }
}

export async function reset() {
  pause();
  if (!S.simId) { discardSim(); return; }
  try {
    const out = await api("/api/sim/reset", { sim_id: S.simId });
    S.simId = out.sim_id; S.plan = out.plan; S.sim = null; S.heat = null;
    clearLog(); lastBanner = ""; banner("", "");
    await handle(out);
  } catch {
    discardSim();
  }
}

export async function obstacle(cell, action) {
  if (!S.simId) return;
  const L = S.L;
  try {
    const out = await api("/api/sim/obstacle", { sim_id: S.simId, pos: [Math.floor(cell / L.cols), cell % L.cols], action });
    await handle(out);
  } catch (e) { banner("error", e.message); }
}

export async function chaos() {
  if (!(await ensureSim())) return;
  try {
    const out = await api("/api/sim/chaos", { sim_id: S.simId });
    if (!out.ok) banner("warn", out.message);
    await handle(out);
  } catch (e) { banner("error", e.message); }
}
