// Benchmarks tab (precomputed CSV/PNG + quick in-browser run) and About-tab algorithm cards.
import { api } from "./api.js";
import { lineChart, PALETTE } from "./charts.js";
import { banner } from "./panels.js";
import { $ } from "./store.js";

const CARDS = [
  ["Queue (Lec 07)", "ENQUEUE / DEQUEUE O(1)", "CLRS circular queue with head / tail: n slots hold n − 1 items (empty: head = tail, full: head = tail + 1). Doubles instead of overflowing."],
  ["Stack (Lec 07)", "PUSH / POP O(1)", "Array stack S[1..top], top = 0 means empty (Lab 05). Drives DFS without recursion."],
  ["Min-heap (Lec 05)", "MIN-HEAPIFY O(log n), BUILD O(n)", "Lab 03 heap as a MIN-heap: HEAP-EXTRACT-MIN, MIN-HEAP-INSERT, HEAP-DECREASE-KEY. The priority queue Q of Dijkstra and A*."],
  ["BFS (Lec 10)", "O(V + E) = O(V)", "CLRS BFS(G, s): WHITE / GRAY / BLACK colours, d[v], π[v]. Optimal only for equal edge costs — on weighted grids it ignores costs."],
  ["DFS (Lec 11)", "O(V + E)", "DFS-VISIT with discovery / finish times, run on our own stack. Finds A path, not the shortest — shown for contrast."],
  ["Dijkstra (Lec 12)", "O((V + E) log V)", "INITIALIZE-SINGLE-SOURCE, then EXTRACT-MIN + RELAX; S = finished set. Lazy deletion instead of DECREASE-KEY. Early exit at the goal."],
  ["Bellman-Ford (Lec 12)", "O(V · E)", "RELAX every edge |V| − 1 times (stops early when a pass changes nothing) + negative-cycle check. Same costs as Dijkstra, many more operations."],
  ["A*", "O((V + E) log V) worst", "f = g + h, h = Manhattan × min edge cost (admissible & consistent). Ties → larger g. Same cost as Dijkstra, far fewer expansions."],
  ["Distance matrix", "O(m · V log V)", "One full Dijkstra per point of interest (robot, k products, station) instead of m²/2 pairwise searches."],
  ["Nearest neighbour", "O(k²)", "Greedy: always visit the closest unvisited product (ties → lower id)."],
  ["2-opt", "O(k²) per sweep", "Reverse tour segments while Δ = D[a][c]+D[b][d]−D[a][b]−D[c][d] < 0; endpoints fixed. Never worse than NN."],
  ["Held-Karp (Ext.)", "O(2^k · k²) time, O(2^k · k) space", "Exact bitmask DP for k ≤ 12 — measures the optimality gap of the heuristics."],
  ["Merge sort (Lec 04)", "Θ(n log n)", "Top-down MERGE-SORT(A, p, r) + MERGE(A, p, q, r), stable — used instead of sorted()/.sort() (e.g. ordering events)."],
  ["Agent tick", "O(r²) sense + replan cost", "Observe (sensor radius r) → Decide (rules R1–R8) → Act. Replans from the current cell only when a known obstacle hits the remaining path."],
];

let loaded = false;

export async function showBench() {
  if (loaded) return;
  loaded = true;
  try {
    const res = await api("/api/bench/results");
    $("#bench-summary").textContent = res.summary || "No precomputed results yet — run: python bench/run_benchmarks.py --quick";
    $("#bench-pngs").innerHTML = res.png.map((p) => `<figure><img src="bench/results/${p}" alt="${p}" loading="lazy"><figcaption>${p}</figcaption></figure>`).join("");
  } catch (e) { banner("error", e.message); loaded = false; }
}

async function quick() {
  const btn = $("#bench-quick");
  btn.disabled = true; btn.textContent = "Running…";
  try {
    const { rows } = await api("/api/bench/quick", { seed: Date.now() % 1000 });
    const series = (key) => ["bfs", "dijkstra", "astar"].map((a) => ({
      name: { bfs: "BFS", dijkstra: "Dijkstra", astar: "A*" }[a], color: PALETTE[a],
      points: rows.filter((r) => r.algorithm === a).map((r) => [r.V, r[key]]),
    }));
    lineChart($("#bq-time"), { series: series("ms"), xLabel: "V (cells)", yLabel: "median ms" });
    lineChart($("#bq-nodes"), { series: series("nodes_expanded"), xLabel: "V (cells)", yLabel: "nodes expanded" });
  } catch (e) { banner("error", e.message); }
  btn.disabled = false; btn.textContent = "Run quick benchmark (≈3 s)";
}

export function initBench() {
  $("#bench-quick").addEventListener("click", quick);
  $("#algo-cards").innerHTML = CARDS.map(([n, o, d]) => `<div class="card"><b>${n}</b> <span class="big">${o}</span><p>${d}</p></div>`).join("");
}
