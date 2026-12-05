# How RouteWise-Agent maps to the course

Every core algorithm and data structure comes from the Algorithms and Lab course material.
The course follows *Introduction to Algorithms* (CLRS, 3rd ed.). The code uses the same
pseudocode, names and variables (`color`, `d`, `π`, `head`/`tail`, `top`, `RELAX`,
`MIN-HEAPIFY`…), so each file can be read next to the lecture slide it comes from.

| Course material | What the course teaches | Where it is in RouteWise | How we use it |
|---|---|---|---|
| **Lecture 01 – Introduction**, Lecture 03 | Algorithm analysis, Big-O / Θ, empirical timing | `docs/COMPLEXITY.md`, `bench/` | Big-O for every operation, plus log-log time-vs-V plots (slopes BFS 1.07, Dijkstra 1.15) |
| **Lecture 04 – Merge Sort**, Lab 02 Q2 | `MERGE-SORT(A,p,r)`, `MERGE(A,p,q,r)`, T(n)=2T(n/2)+Θ(n) | `core/merge_sort.py` | Top-down recursive merge sort, stable, used instead of `sorted()` (scheduled events are sorted by time) |
| **Lecture 05 – Heapsort**, Lab 03 | `MAX-HEAPIFY`, `BUILD-MAX-HEAP`, priority queues, 0-based `2i+1 / 2i+2` | `core/min_heap.py` | Lab 03 Q2's **min**-heap: `min_heapify`, `build_min_heap`, `heap_extract_min`, `min_heap_insert`, `heap_decrease_key`. This is the priority queue Q in Dijkstra and A* |
| **Lecture 07 – Elementary Data Structures**, Lab 05 Q2 | Circular queue: `head`, `tail`, n slots hold n − 1 items, overflow and underflow | `core/fifo_queue.py` | The BFS queue. Empty when `head == tail`, full when `head == tail + 1`. It doubles in size instead of reporting overflow. Underflow raises an error |
| **Lecture 07**, Lab 05 Q1 | Stack `S[1..top]`, PUSH / POP / underflow | `core/stack.py` | Runs DFS without recursion, so large grids don't hit Python's recursion limit |
| **Lecture 10 – Elementary Graph Algorithms (I)** | Graph representation (adjacency), `BFS(G,s)` with WHITE / GRAY / BLACK, `d`, `π` | `core/grid.py`, `core/bfs.py` | The warehouse grid is the graph: a vertex is a walkable cell, and `Adj[u]` is its 4 neighbours (`Grid.neighbors`). BFS follows CLRS line by line and stops early at the goal |
| **Lecture 11 – Elementary Graph Algorithms (II)** | `DFS`, `DFS-VISIT`, discovery and finish times | `core/dfs.py` | DFS with `d[]` / `f[]` times. It finds *a* path but not the shortest one (big warehouse: 10,593 moves vs 233 for Dijkstra). Shown in the Compare tab as a contrast |
| **Lecture 12 – Shortest Paths** | `INITIALIZE-SINGLE-SOURCE`, `RELAX`, Dijkstra (sets S and Q, no negative weights), Bellman-Ford (relax all edges \|V\|−1 times, negative-cycle check) | `core/relax.py`, `core/dijkstra.py`, `core/bellman_ford.py` | Both algorithms start with `initialize_single_source` and change `d[]` only through `relax`. Edge weight w(u,v) = (cost[u]+cost[v])/2 ≥ 1, which satisfies Dijkstra's "no negative edges" condition. Bellman-Ford gets the same costs but does far more work: O(V·E) |
| Lecture 12 (Dijkstra as "weighted BFS") | Waves spread out from the source | Simulate tab, explored-cells heat map | The heat map animates the cells in the exact order each algorithm expands them |
| Lecture 09 – BST / Lab 06 | Binary search trees | – | Not needed: lookups go straight to flat lists indexed by `cell_id = r·cols + c` in O(1) |
| Lecture 06 – Quicksort | Quicksort | – | Not used: we need a **stable** sort, and merge sort is stable with a guaranteed Θ(n log n) |

## Beyond the lectures (built on the same tools)

| Piece | Built from |
|---|---|
| A* (`core/astar.py`) | Dijkstra plus a heuristic h = Manhattan × min edge cost (admissible and consistent). Same priority queue and the same idea as RELAX |
| Distance matrix (`core/distance_matrix.py`) | m runs of `dijkstra_all`, one per robot / product / station |
| Tour order (`core/tour.py`) | Nearest neighbour, 2-opt and Held-Karp DP over the distance matrix |
| Agent (`core/agent.py`) | Observe → Decide → Act loop. Replans with the chosen search algorithm when a new obstacle is sensed |

## Common rules from the project announcement

- **From scratch:** `tools/check_core_purity.py` fails the build if anything in `routewise/core/` uses `sorted`, `.sort()`, `heapq`, `dict`, `set`, `collections` and similar. Built-ins appear only in I/O (the API's JSON), plotting and the UI, which the rules allow.
- **Tests and edge cases:** `tests/` has unit tests for every structure and algorithm, including the course-specific ones in `tests/test_course_algorithms.py`: queue wrap-around, n − 1 capacity, underflow, stack underflow, RELAX, Bellman-Ford = Dijkstra, and DFS paths that are valid but not shortest.
- **Complexity and empirical check:** `docs/COMPLEXITY.md` and the Benchmarks tab.
