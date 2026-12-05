# Benchmark summary (full)

Machine: Windows-11-10.0.26300-SP0 · AMD64 Family 25 Model 68 Stepping 1, AuthenticAMD · Python 3.15.2
Generated: 2026-12-05 10:36 · total runtime 87.2 s

## 1. Empirical complexity — log-log slope of median time vs V

| density | BFS | Dijkstra | A* |
|---|---|---|---|
| 0.10 | 1.07 | 1.14 | 0.97 |
| 0.25 | 1.07 | 1.15 | 0.98 |
| 0.35 | 0.96 | 1.05 | 1.14 |

Expected: BFS ≈ 1 (linear, O(V)); Dijkstra/A* ≈ 1 + a small log factor (O(V log V)).

Nodes expanded at the largest grid (median):

| density | BFS | Dijkstra | A* |
|---|---|---|---|
| 0.10 | 35991 | 35991 | 1854 |
| 0.25 | 29764 | 29764 | 2694 |
| 0.35 | 24505 | 24505 | 10262 |

## 2. BFS path cost vs optimal (Dijkstra)

- unit-cost grids: mean excess 0.00% (BFS is optimal here)
- weighted grids (cost 1–9): mean excess 36.9%, max 58.5%

## 3. Tour quality (40×40 warehouses)

| k | NN vs fixed | 2-opt vs fixed | NN gap to optimal | 2-opt gap to optimal |
|---|---|---|---|---|
| 4 | 12.9% | 18.1% | 6.13% | 0.00% |
| 6 | 29.5% | 34.3% | 7.98% | 0.56% |
| 8 | 35.4% | 41.8% | 10.78% | 0.33% |
| 10 | 43.0% | 47.8% | 10.03% | 0.91% |
| 12 | 46.4% | 51.7% | 13.10% | 1.89% |
| 20 | 55.6% | 61.8% | — (k>12) | — (k>12) |
| 30 | 63.9% | 68.5% | — (k>12) | — (k>12) |

## 4. Tour runtime (mean ms)

| k | NN | NN+2-opt | Held-Karp |
|---|---|---|---|
| 4 | 0.006 | 0.015 | 0.04 |
| 6 | 0.006 | 0.016 | 0.18 |
| 8 | 0.007 | 0.021 | 1.02 |
| 10 | 0.009 | 0.029 | 5.99 |
| 12 | 0.018 | 0.054 | 42.97 |
| 20 | 0.030 | 0.142 | — |
| 30 | 0.070 | 0.368 | — |

## 5. Replanning vs obstacle events (30×30, 8 products)

| events | mean replans | mean extra distance | DONE rate |
|---|---|---|---|
| 0 | 0.00 | 0.00 | 100% |
| 1 | 0.20 | 0.20 | 100% |
| 2 | 1.20 | 10.50 | 90% |
| 4 | 1.70 | 12.20 | 100% |
| 8 | 3.10 | 25.80 | 100% |
| 16 | 5.90 | 50.70 | 90% |

## 6. Lazy deletion vs indexed decrease-key (Extension, weighted grids)

| n | lazy ms | indexed ms |
|---|---|---|
| 20 | 0.6191 | 0.6084 |
| 40 | 3.2976 | 3.2741 |
| 60 | 9.0197 | 10.5088 |
| 80 | 13.2463 | 14.4454 |
| 100 | 21.175 | 23.262 |

Plots: see the PNG files in this folder (made by bench/plots.py).
