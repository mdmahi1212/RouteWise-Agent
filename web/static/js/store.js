// Shared client state (the server stays authoritative for the simulation).
export const S = {
  L: null,                 // client layout model (see api.js fromJson)
  tool: "shelf", costBrush: 5,
  sim: null, simId: null, plan: null,   // server simulation state
  preview: null,           // /api/tour result for the current layout (before running)
  validation: null,
  heat: null,              // {order, upto, color}
  overlays: { heat: true, path: true, trail: true, sensor: true, costs: false, order: true, known: false },
  playing: false, busy: false, speed: 8,
  zoom: 1, pan: { x: 0, y: 0 }, hover: -1,
  robotAnim: null,         // {from, to, t0, dur}
};

export const $ = (sel) => document.querySelector(sel);
export const $$ = (sel) => Array.from(document.querySelectorAll(sel));
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function params() {
  return {
    algorithm: $("#algorithm").value, strategy: $("#strategy").value,
    sensor_radius: Math.max(1, Math.min(3, parseInt($("#sensor").value, 10) || 1)),
    seed: Math.max(0, parseInt($("#seed").value, 10) || 0),
  };
}
