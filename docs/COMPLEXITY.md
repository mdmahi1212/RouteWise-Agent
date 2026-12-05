# Complexity Analysis

Notation: grid with **V = rows × cols** cells, **E** edges between adjacent walkable cells, **k** products,
**m = k + 2** points of interest (robot, k products, station), **L** path length, **r** sensor radius.

## Grid-specific simplifications

- 4-connected grid: every cell has at most 4 neighbours, so there are at most 4V directed arcs
  (≤ 2V undirected edges): **E ≤ 4V = O(V)**. Therefore O(V + E) = **O(V)** and O((V + E) log V) = **O(V log V)**.
- Neighbour lookup is O(1): ids are `r·cols + c`, neighbours are `id ± 1`, `id ± cols` with bounds checks,
  in the fixed order **Up, Right, Down, Left** (deterministic outputs).
- All per-cell bookkeeping (`visited`, `dist`, `parent`, `closed`) uses **flat lists of length V** — O(1) access, O(V) space,
  no hashing.

## Symmetric edge cost — why `(cost[u] + cost[v]) / 2`

Each walkable cell has a traversal cost 1–9. Moving `u → v` costs `(cost[u] + cost[v]) / 2`, which equals the cost of
`v → u`. The graph is therefore **undirected**, so `d(a,b) = d(b,a)` and the distance matrix is symmetric.

An "enter-cost" model (`u → v` costs `cost[v]`) would make `d(a,b) ≠ d(b,a)` in general. 2-opt reverses a segment
`b … c` of the tour and only re-prices the two boundary edges, `Δ = D[a][c] + D[b][d] − D[a][b] − D[c][d]`. That is
correct **only if** traversing the reversed segment costs the same as the original — i.e. only on a symmetric graph.
With the symmetric model, 2-opt's Δ is exact. On unit-cost grids every edge costs exactly 1.

## Core data structures

| Operation | Time | Space | Justification |
|---|---|---|---|
| `FifoQueue.enqueue` (ENQUEUE) | amortized O(1) | O(n) | CLRS circular array, `head`/`tail`; n slots hold n − 1 items; doubling copies n items once per n pushes |
| `FifoQueue.dequeue / peek` (DEQUEUE) | O(1) | — | advance `head` modulo n; underflow when `head == tail` |
| `Stack.push / pop` | O(1) (push amortized) | O(n) | `S[1..top]`, underflow when `top == 0` (Lab 05) |
| `MinHeap.min_heap_insert / heap_extract_min` | O(log n) | O(n) | sift up / MIN-HEAPIFY along one root-to-leaf path |
| `MinHeap.heap_minimum` | O(1) | — | root of the array |
| `MinHeap.build_min_heap` | O(n) | O(n) | MIN-HEAPIFY from n/2 − 1 down to 0; Σ heights = O(n) (CLRS §6.3) |
| `IndexedMinHeap.decrease_key` (Ext.) | O(log n) | O(n) | `pos[]` array locates the entry, then sift up |
| `merge_sort` | Θ(n log n) | O(n) | top-down MERGE-SORT(A,p,r); T(n) = 2T(n/2) + Θ(n); stable |
| `initialize_single_source` / `relax` | O(V) / O(1) | O(V) | CLRS §24 — shared by Dijkstra and Bellman-Ford |
| `Grid.neighbors` | O(1) | O(1) | at most 4 checks |
| `reconstruct(parent, dst)` | O(L) | O(L) | follow parents, then two-pointer in-place reversal |

### Lazy deletion vs decrease-key

Dijkstra/A* need "decrease-key". We use **lazy deletion**: push a new `(dist, tiebreak, cell)` entry whenever a
distance improves and, on pop, **skip entries whose cell is already `closed`**. Each relaxation pushes at most one
entry, so the heap holds at most **O(E)** entries; with E = O(V) that is O(V) entries and each pop costs
O(log E) = O(log V²) = O(2 log V) = **O(log V)**. Same bound O((V+E) log V) as a true decrease-key heap, with simpler
code. The Extension `IndexedMinHeap` (with a `pos[]` array) is benchmarked against it in `bench/results/heap_comparison.png`.

## Pathfinding

| Algorithm | Time | Space | Notes |
|---|---|---|---|
| BFS | **O(V + E) = O(V)** | O(V) | each cell enqueued at most once (marked visited on enqueue) |
| Dijkstra (single target) | **O((V + E) log V) = O(V log V)** | O(V) | early exit when the goal is popped |
| `dijkstra_all` | O(V log V) | O(V) | no early exit; returns `dist[]`, `parent[]` for the whole grid |
| A* | worst case **O(V log V)** | O(V) | in practice expands far fewer cells (see benchmarks) |
| Bellman-Ford (Lecture 12) | **O(V · E) = O(V²)** | O(V) | ≤ \|V\|−1 passes relaxing every edge; stops early when a pass changes nothing; negative-cycle check |
| DFS (Lecture 11) | **O(V + E) = O(V)** | O(V) | explicit stack instead of recursion; path valid but **not** shortest |
| Weighted A* (w = 1.5, Ext.) | O(V log V) worst | O(V) | faster, **not** guaranteed optimal (cost ≤ w × optimal) |

**BFS on weighted grids.** BFS minimises the *number of steps*, not the cost. On a grid with costs 1–9 it can walk
straight through a cost-9 aisle when a slightly longer cost-1 detour is cheaper. We still report BFS's *real* weighted
path cost so the difference is visible (preset 4, `bfs_suboptimality.png`).

### A* heuristic: admissibility and consistency (proof sketch)

`h(n) = manhattan(n, goal) × c_min`, where `c_min` = smallest walkable cell cost in the grid.

- Every edge costs `(cost[u] + cost[v]) / 2 ≥ c_min`.
- Every move changes the Manhattan distance to the goal by exactly 1, so any path from n to the goal has at least
  `manhattan(n, goal)` edges ⇒ its cost ≥ `manhattan(n, goal) · c_min = h(n)`. **Admissible** (never overestimates).
- For an edge `u → v`: `h(u) − h(v) ≤ c_min · 1 ≤ c(u, v)` ⇒ `h(u) ≤ c(u, v) + h(v)`. **Consistent**, so f-values are
  non-decreasing along any path, the first time a node is popped its g-value is final, and closed nodes never reopen.
  Hence A* returns exactly the Dijkstra cost (tested on 200 random weighted grids).
- Plain `manhattan × 1` is also admissible here (c_min ≥ 1) but **weaker** when all costs are higher (e.g. c_min = 3):
  a smaller h means more expansions.
- `manhattan × 5` on a grid where some edges cost 1 **overestimates**: h can exceed the true remaining cost, A* may
  pop the goal via a costlier path first and **return a non-optimal path**.
- Tie-breaking: equal f ⇒ prefer **larger g** (deeper node, closer to the goal), then insertion order. On open floors
  this avoids expanding the whole "f-plateau" and noticeably reduces expansions.

## Pickup-order optimisation

| Operation | Time | Space | Justification |
|---|---|---|---|
| Distance matrix | **O(m · V log V)** | O(m · V) | one `dijkstra_all` per POI; parents kept to rebuild legs lazily |
| Fixed order | O(k) | O(k) | baseline, just sums D |
| Nearest neighbour | **O(k²)** | O(k) | k steps, each scans ≤ k candidates |
| 2-opt | **O(k²) per sweep** | O(k) | all (i, j) pairs with fixed endpoints; Δ is O(1); reversal O(k) only when accepted |
| Held-Karp (Ext.) | **O(2^k · k²)** | **O(2^k · k)** | states (mask, last) × k transitions; enabled only for k ≤ 12 |
| Brute force (tests only) | O(k! · k) | O(k) | own permutation generator, k ≤ 7 |

**Why m Dijkstra runs instead of pairwise A\*?** We need all m(m−1)/2 pairwise distances. One `dijkstra_all` from a POI
settles the *whole grid*, giving its distance to every other POI at once, so m runs cost O(m · V log V). Pairwise A*
would be m²/2 searches; even if each A* is cheaper than a full Dijkstra, for m ≥ ~6 the quadratic number of searches
loses, and the per-POI parent arrays also give us every leg's path for free.

**2-opt guarantees.** It starts from the NN tour and only accepts moves with Δ < −ε, so the cost strictly decreases and
`cost(2-opt) ≤ cost(NN)` always (tested). Endpoints (robot, station) are never moved.

**Held-Karp blow-up.** k = 12 ⇒ 2^12 · 144 ≈ 590 k transitions; k = 20 would be ≈ 419 M — hence the cap and the
heuristics. `tour_runtime.png` shows the exponential curve versus the polynomial heuristics.

## Agent / simulation

| Operation | Time | Notes |
|---|---|---|
| Observe (sense) | O(r²) | cells within Manhattan radius r (≤ 2r² + 2r + 1) |
| R3 check (obstacle on remaining path) | O(L) | scan of the remaining planned path |
| Replan (R3) | one search: O(V log V) (O(V) for BFS) | from the **current** cell, on the known map |
| Re-optimise tour (R4/R8) | O(m · V log V + strategy) | distance matrix rows from the current cell + strategy |
| Move (R7) | O(1) | one cell per tick |

## Empirical results

See `bench/results/SUMMARY.md` (auto-generated) for the measured log-log slopes of time vs V, nodes expanded,
BFS excess cost, tour improvement and optimality gap, Held-Karp runtime and replanning cost. The fitted slopes are the
**empirical check** of the Big-O claims above: BFS ≈ 1 (linear) and Dijkstra/A* slightly above 1 (the log factor).
