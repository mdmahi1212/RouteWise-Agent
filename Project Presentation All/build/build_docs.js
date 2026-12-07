// Builds the presentation preparation guide and the speaker-scripts handout.
const fs = require("fs");
const path = require("path");
const sharp = require("sharp");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ImageRun, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, LevelFormat, TableOfContents, Header, Footer, PageNumber, PageBreak,
} = require("docx");
const SCRIPT = require("./scripts.js");

const OUTDIR = process.argv[2] || __dirname;
const IMG = path.join(__dirname, "img");
const FIG = path.join(__dirname, "doc_img");
const NAVY = "14315F", ORANGE = "E8590C", MUTED = "5E6877", GREY_FILL = "F3F5F8";
const FONT = "Calibri";
const PAGE_W = 11906, MARGIN = 1134, CONTENT = PAGE_W - 2 * MARGIN; // A4, 2 cm margins

// ---------- inline markup: **bold**, `code` ----------
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: t.slice(1, -1), font: "Consolas", size: 20, color: "8A3A00", ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, o.run), spacing: { after: 120, line: 290 }, ...o.para });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)], pageBreakBefore: true });
const H1n = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const B = (t, level = 0) => new Paragraph({ numbering: { reference: "bullets", level }, children: runs(t), spacing: { after: 60, line: 280 } });
let numRef = 0;
const NL = (items) => { const ref = "num" + (numRef++); numberingConfigs.push(ref); return items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t), spacing: { after: 60, line: 280 } })); };
const numberingConfigs = [];
const CODE = (lines) => lines.map((l, i) => new Paragraph({
  children: [new TextRun({ text: l.length ? l : " ", font: "Consolas", size: 19 })],
  shading: { type: ShadingType.CLEAR, color: "auto", fill: "F4F6F9" },
  spacing: { after: 0, before: i === 0 ? 80 : 0, line: 250 },
  indent: { left: 200, right: 200 },
  border: i === 0 ? { top: { style: BorderStyle.SINGLE, size: 4, color: "D5DAE1", space: 4 } } : (i === lines.length - 1 ? { bottom: { style: BorderStyle.SINGLE, size: 4, color: "D5DAE1", space: 4 } } : undefined),
})).concat([new Paragraph({ spacing: { after: 80 }, children: [] })]);
const NOTE = (label, t, fill = "FFF4EB", color = ORANGE) => new Paragraph({
  children: [new TextRun({ text: label + "  ", bold: true, color }), ...runs(t)],
  shading: { type: ShadingType.CLEAR, color: "auto", fill },
  spacing: { before: 80, after: 160, line: 280 }, indent: { left: 150, right: 150 },
  border: { left: { style: BorderStyle.SINGLE, size: 18, color, space: 8 } },
});
async function FIGURE(file, caption, widthIn = 6.2) {
  const meta = await sharp(file).metadata();
  const w = Math.round(widthIn * 96), h = Math.round(w * meta.height / meta.width);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: w, height: h }, altText: { title: caption, description: caption, name: path.basename(file) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ text: caption, italics: true, size: 19, color: MUTED })] }),
  ];
}
function TABLE(header, rows, widths) {
  const total = widths.reduce((a, b) => a + b, 0);
  const scale = CONTENT / total;
  const w = widths.map((x) => Math.round(x * scale));
  w[w.length - 1] += CONTENT - w.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "D5DAE1" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const cell = (t, i, head) => new TableCell({
    width: { size: w[i], type: WidthType.DXA }, borders,
    shading: head ? { type: ShadingType.CLEAR, color: "auto", fill: "E9EDF3" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ children: runs(String(t), head ? { bold: true, color: NAVY } : {}), spacing: { after: 0, line: 260 } })],
  });
  return new Table({
    width: { size: CONTENT, type: WidthType.DXA }, columnWidths: w,
    rows: [new TableRow({ tableHeader: true, children: header.map((t, i) => cell(t, i, true)) }), ...rows.map((r) => new TableRow({ children: r.map((t, i) => cell(t, i, false)) }))],
  });
}
const GAP = () => new Paragraph({ spacing: { after: 120 }, children: [] });

const styles = {
  default: { document: { run: { font: FONT, size: 22, color: "1B2230" } } },
  paragraphStyles: [
    { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONT, size: 56, bold: true, color: NAVY }, paragraph: { spacing: { before: 0, after: 120 }, keepNext: true } },
    { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 34, bold: true, color: NAVY }, paragraph: { spacing: { before: 120, after: 160 }, keepNext: true, outlineLevel: 0 } },
    { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 27, bold: true, color: NAVY }, paragraph: { spacing: { before: 280, after: 100 }, keepNext: true, outlineLevel: 1 } },
    { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 23, bold: true, color: ORANGE }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
  ],
};
const numbering = () => ({
  config: [
    { reference: "bullets", levels: [
      { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1000, hanging: 270 } } } },
    ] },
    ...numberingConfigs.map((ref) => ({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] })),
  ],
});
const pageSetup = { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } };
const header = (t) => ({ default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: t, size: 17, color: "8C95A3" })] })] }) });
const footer = () => ({ default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "8C95A3" })] })] }) });

function scriptSection(sp) {
  const out = [];
  const info = SCRIPT.speakers[sp - 1];
  out.push(H2(`Speaker ${sp}: ${info.topic}`));
  out.push(P(`**Slides ${info.slides}**  ·  about ${info.minutes} minutes  ·  Name: ______________________`, { run: { color: MUTED } }));
  for (const s of SCRIPT.slides.filter((x) => x.speaker === sp)) {
    out.push(H3(`Slide ${s.n}: ${s.title}`));
    for (const t of s.text) out.push(P(t, { para: { spacing: { after: 110, line: 300 } } }));
  }
  return out;
}

(async () => {
  // ================= Guide =================
  const c = [];
  c.push(new Paragraph({ spacing: { before: 2400, after: 0 }, children: [new TextRun({ text: "DESIGN AND ANALYSIS OF ALGORITHMS  ·  TERM PROJECT", size: 20, bold: true, color: ORANGE })] }));
  c.push(new Paragraph({ style: "Title", spacing: { before: 200, after: 120 }, children: [new TextRun("RouteWise")] }));
  c.push(new Paragraph({ spacing: { after: 400 }, children: [new TextRun({ text: "Presentation preparation guide", size: 36, color: NAVY })] }));
  c.push(P("This guide explains the whole project for the five presenters: the problem, the system, every data structure and algorithm with examples and pictures, the results, the live demo, the speaker scripts and answers to questions the examiner is likely to ask. Read Sections 1–4 together, then each presenter studies their own part in depth."));
  c.push(GAP());
  c.push(...await FIGURE(path.join(IMG, "view3d.png"), "RouteWise running a three-robot plan in the 3D view", 6.0));
  c.push(new Paragraph({ children: [new PageBreak()] }));
  c.push(H1n("Contents"));
  c.push(new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }));
  c.push(P("If the table is empty, right-click it in Word and choose Update Field.", { run: { italics: true, color: MUTED, size: 19 } }));

  // 1. Plan
  c.push(H1("1. Presentation plan"));
  c.push(P("The talk has 18 slides and takes about 17 minutes plus the live demo and questions. Each presenter speaks for 3–4 minutes. Hand over with one sentence that names the next speaker, as written in the scripts."));
  c.push(TABLE(["Speaker", "Slides", "Topic", "Time"], SCRIPT.speakers.map((s) => [`Speaker ${s.id}`, s.slides, s.topic, `${s.minutes} min`]), [1.2, 0.9, 4.2, 0.8]));
  c.push(GAP());
  c.push(H2("Slide list"));
  c.push(TABLE(["#", "Slide", "Speaker"], SCRIPT.slides.map((s) => [s.n, s.title, `Speaker ${s.speaker}`]), [0.5, 4.5, 1.3]));
  c.push(H2("Practical tips"));
  c.push(B("The deck has animations: when a slide opens, its parts appear one after another automatically. Wait a second before talking about the next block."));
  c.push(B("The full script for each slide is also in the PowerPoint speaker notes. Use Presenter View (Slide Show → Use Presenter View) to see it while presenting."));
  c.push(B("Do not read the script word for word. Learn the key sentence of each slide and say the rest in your own words."));
  c.push(B("Start the app before the presentation (Section 11) and keep the browser tab open behind PowerPoint."));
  c.push(B("When you point at a picture, say what the colours mean (for example: blue = BFS, purple = Dijkstra, green = A*, orange = the route)."));

  // 2. Project summary
  c.push(H1("2. The project in one page"));
  c.push(P("**What it is.** RouteWise is a web application that simulates warehouse robots. Up to three robots collect items from shelves and return to their home cells. The user builds a warehouse on a grid, chooses algorithms, and watches the robots move in a 3D view or on a 2D map."));
  c.push(P("**Why it is an algorithms project.** The job is broken into three classic problems: shortest paths on a graph, ordering stops (a small travelling-salesman-style problem), and coordinating several agents in time. Each part is solved with a different algorithm, and the app lets us compare them and measure them."));
  c.push(P("**Technology.** Python with the Flask web framework for the server and the planning code; JavaScript with Three.js for the 3D view and an HTML canvas for the 2D map; SQLite to save layouts and benchmark results; Python's unittest for the 88 tests."));
  c.push(H2("How to run it"));
  c.push(...CODE(["py -m venv .venv", ".venv\\Scripts\\Activate.ps1", "py -m pip install -r requirements.txt", "py app.py", "# then open http://127.0.0.1:5000", "", "py -m unittest discover -s tests -v    # run the tests"]));
  c.push(H2("Where things are in the code"));
  c.push(TABLE(["Folder / file", "What it contains"], [
    ["`app.py`", "Starts the Flask server"],
    ["`web/server.py`", "The JSON API: /api/plan, /api/search, /api/compare, /api/benchmark, /api/layouts, /api/ai/…"],
    ["`web/static/js/`", "Browser code: main.js (controller), scene.js (3D), map2d.js (2D map), compare.js, assistant.js (AI tab)"],
    ["`src/data_structures/`", "queue.py, min_heap.py, hash_map.py"],
    ["`src/algorithms/`", "bfs.py, dijkstra.py, astar.py, nearest_neighbor.py, two_opt.py, greedy_insertion.py, space_time_astar.py"],
    ["`src/warehouse/`", "grid.py (cells, shelves, pickups) and graph.py (grid → graph, neighbours)"],
    ["`src/services/`", "simulation_controller.py (one robot), fleet_controller.py (2–3 robots)"],
    ["`src/benchmark/`", "Seeded benchmark warehouses and the benchmark runner"],
    ["`src/ai/`", "Optional AI assistant: model discovery, chat, action checks"],
    ["`tests/`", "88 unit tests"],
  ], [2.2, 5]));

  // 3. Model
  c.push(H1("3. The problem as a graph"));
  c.push(P("The warehouse is a grid of rows × columns. Each cell is free, a shelf, or an obstacle. Free cells are **vertices**. A robot can move to the cell above, below, left or right if it is free; each such move is an **edge** with cost 1. Shelves and obstacles are not vertices, so paths go around them automatically."));
  c.push(...await FIGURE(path.join(FIG, "grid_graph.png"), "Figure 1. A small warehouse as a graph. Grey dots are vertices, thin lines are edges, dark cells are shelves.", 5.6));
  c.push(P("In the code (`src/warehouse/graph.py`), cell (row, column) gets the vertex number `row × columns + column`. The function `neighbors(vertex)` checks the four directions and returns the free ones. Using numbers instead of (row, column) pairs lets the algorithms use plain arrays for distances and parents."));
  c.push(H2("Notation used everywhere"));
  c.push(TABLE(["Symbol", "Meaning"], [
    ["V", "number of cells (vertices) in the grid"],
    ["E", "number of possible moves (edges); at most 4V, so O(E) = O(V) on a grid"],
    ["k", "number of pickup items"],
    ["R", "number of robots (1 to 3)"],
    ["S", "cost of one shortest-path search (BFS, Dijkstra or A*)"],
    ["T", "number of time ticks in a schedule"],
  ], [1.2, 6]));
  c.push(H2("The three sub-problems"));
  c.push(...NL([
    "**Shortest path:** the fewest moves between two cells → BFS, Dijkstra, A*.",
    "**Pickup order:** the order in which one robot visits its items → Nearest Neighbor, improved by 2-opt.",
    "**Fleet:** which robot takes which item, and exact moves without collisions → greedy insertion, then space-time A*.",
  ]));
  c.push(NOTE("Goal", "minimise the time when the last robot is back home (called the makespan). Total steps walked is reported as a second measure."));
  c.push(NOTE("Rules", "each item is collected exactly once; two robots may never be in the same cell at the same tick or swap cells head-on; a robot may wait in place.", "EEF5FC", "1C7ED6"));

  // 4. System design
  c.push(H1("4. System design"));
  c.push(...await FIGURE(path.join(FIG, "pipeline.png"), "Figure 2. What happens when the user presses Plan.", 6.6));
  c.push(H2("Step by step"));
  c.push(...NL([
    "The browser sends the layout (grid size, shelves, obstacles, pickups, robot homes and positions), the chosen pathfinder and the 2-opt option to `POST /api/plan`.",
    "The server rebuilds a `WarehouseGrid` and a `WarehouseGraph` from that layout.",
    "Distances between important cells are computed with the chosen pathfinder and stored in a `HashMap`, so a distance is computed only once.",
    "One robot: `SimulationController` builds the order with Nearest Neighbor, optionally improved with 2-opt. Two or three robots: `FleetController` assigns items with greedy insertion, optionally improves each robot's order with 2-opt, then schedules all robots with space-time A*.",
    "The server returns, for each robot, the list of cells it occupies at each tick. The browser animates this list in 3D or 2D.",
    "If an obstacle is added during playback, the browser sends the robots' current positions and the remaining items, and the plan is computed again from there.",
  ]));
  c.push(H2("Other API endpoints"));
  c.push(TABLE(["Endpoint", "Purpose"], [
    ["`POST /api/search`", "One search (BFS, Dijkstra or A*) for the Search tab; returns explored cells in order"],
    ["`POST /api/compare`", "Runs 2–3 options on the same layout for the side-by-side view"],
    ["`POST /api/benchmark`", "Seeded warehouses from 10×10 to 80×80; time and explored cells"],
    ["`GET/POST /api/layouts`", "Save and load layouts (SQLite)"],
    ["`/api/ai/providers`, `/api/ai/models`, `/api/ai/chat`", "Optional AI assistant"],
  ], [2.6, 4.6]));

  // 5. Data structures
  c.push(H1("5. Data structures"));
  c.push(...await FIGURE(path.join(FIG, "data_structures.png"), "Figure 3. Queue (circular array), MinHeap (tree stored in an array) and HashMap (buckets with chains).", 6.6));
  c.push(H2("5.1 Queue (circular array)"));
  c.push(P("**Idea.** A first-in, first-out list stored in a fixed array. Two indexes, `front` and `rear`, move forward and wrap around to 0 at the end of the array (`rear = (rear + 1) mod capacity`). Nothing is ever shifted, so both operations are constant time."));
  c.push(P("**Used by** BFS, which needs to process cells in the order they were discovered."));
  c.push(TABLE(["Operation", "Time", "Note"], [["enqueue(x)", "O(1)", "write at rear, move rear"], ["dequeue()", "O(1)", "read at front, move front"], ["Space", "O(V)", "capacity = number of cells"]], [2, 1.2, 4]));
  c.push(NOTE("Why not a Python list?", "`list.pop(0)` shifts every remaining element, which costs O(n) each time and would make BFS O(V²)."));
  c.push(H2("5.2 MinHeap (binary heap)"));
  c.push(P("**Idea.** A complete binary tree stored in an array where every parent is smaller than or equal to its children, so the smallest item is always at index 0. For the item at index i, the children are at 2i + 1 and 2i + 2, and the parent is at (i − 1) / 2."));
  c.push(...NL([
    "**insert:** put the new item at the end, then swap it with its parent while it is smaller (sift up).",
    "**extract_min:** take index 0, move the last item to index 0, then swap it with its smaller child while it is larger (sift down).",
  ]));
  c.push(P("Both walk one path of the tree, whose height is log n, so both are **O(log n)**. Items are tuples such as `(priority, sequence, vertex)`; the sequence number breaks ties so equal priorities come out in insertion order."));
  c.push(P("**Example.** Heap array [3, 5, 4, 8, 6, 7, 9]. extract_min returns 3. The last item 9 moves to the root; it is larger than its smaller child 4, so they swap: [4, 5, 9, 8, 6, 7]; 9 is larger than its child 7, swap again: [4, 5, 7, 8, 6, 9]. Done."));
  c.push(H2("5.3 HashMap (separate chaining)"));
  c.push(P("**Idea.** An array of buckets. A key is turned into a bucket index with `(key × 2654435761) mod capacity` (multiplicative hashing, which spreads nearby numbers across buckets). Each bucket is a short list (a chain) of [key, value] pairs. When the map is more than 75% full, the bucket array doubles and every entry is placed again."));
  c.push(P("Keys are non-negative integers. A pair of cells is turned into one number: `vertex(a) × V + vertex(b)`. In space-time A*, (cell, stop, tick) is combined the same way."));
  c.push(TABLE(["Operation", "Time", "Note"], [["put / get / contains", "O(1) average", "short chains because the load stays ≤ 0.75"], ["Worst case", "O(n)", "if every key landed in one bucket"], ["Resize", "O(n), rare", "amortised O(1) per put"]], [2, 1.5, 4]));
  c.push(P("**Used for** the distance cache in fleet planning and the 'earliest arrival' table in space-time A*."));

  // 6. Shortest paths
  c.push(H1("6. Shortest-path algorithms"));
  c.push(P("All three return the same three things: the path as a list of cells, its length, and the list of cells explored (used for the search animation and the benchmark). All three rebuild the path at the end by following `parent` pointers from the goal back to the start and reversing the list."));
  c.push(H2("6.1 Breadth-first search (BFS)"));
  c.push(P("**Idea.** Explore the grid in rings: first all cells 1 step away, then all cells 2 steps away, and so on. A queue keeps the cells in that order. Because every move costs 1, the first time a cell is reached is the shortest way to it."));
  c.push(...CODE([
    "BFS(graph, start, goal):",
    "    queue ← [start];  visited[start] ← true;  dist[start] ← 0",
    "    while queue is not empty:",
    "        v ← dequeue()",
    "        if v = goal: stop",
    "        for each neighbour u of v:",
    "            if not visited[u]:",
    "                visited[u] ← true;  parent[u] ← v;  dist[u] ← dist[v] + 1",
    "                enqueue(u)",
    "    rebuild the path from goal using parent[]",
  ]));
  c.push(...await FIGURE(path.join(FIG, "bfs_rings.png"), "Figure 4. BFS distances from S. Every number is the shortest number of moves; G is reached at distance 14.", 5.2));
  c.push(P("**Complexity.** Every cell is enqueued at most once and every edge is checked at most twice: **O(V + E)** time, **O(V)** space for the queue and the arrays."));
  c.push(P("**Limitation.** BFS is correct only when all moves have the same cost. It also searches in every direction, even away from the goal."));
  c.push(H2("6.2 Dijkstra's algorithm"));
  c.push(P("**Idea.** Keep the best known cost for every cell. Repeatedly take the unfinished cell with the **smallest** known cost from a min-heap, and try to improve its neighbours: if `cost[v] + w(v, u) < cost[u]`, update `cost[u]` and push u into the heap. This update is called **relaxation**."));
  c.push(...CODE([
    "Dijkstra(graph, start, goal):",
    "    cost[all] ← ∞;  cost[start] ← 0;  heap ← [(0, start)]",
    "    while heap is not empty:",
    "        (c, v) ← extract_min()",
    "        if c > cost[v]: continue          # an old, outdated entry",
    "        if v = goal: stop",
    "        for each neighbour u of v:",
    "            if cost[v] + 1 < cost[u]:",
    "                cost[u] ← cost[v] + 1;  parent[u] ← v",
    "                insert((cost[u], u))",
  ]));
  c.push(P("**Why it is correct.** When a cell is taken out of the heap with the smallest cost, no cheaper way to it can appear later, because all other paths would go through cells that already cost at least as much (costs are never negative)."));
  c.push(P("**Complexity.** Each relaxation can push one heap entry, and each heap operation costs O(log V): **O((V + E) log V)** time, **O(V + E)** space in the worst case for the heap entries."));
  c.push(NOTE("On our grid", "every move costs 1, so Dijkstra gives exactly the same distances as BFS but is a little slower because of the heap. We include it because it is the general method when moves can have different costs."));
  c.push(H2("6.3 A* search"));
  c.push(P("**Idea.** Dijkstra plus a guess of the remaining distance. Each cell gets a priority `f(n) = g(n) + h(n)`, where g is the number of steps from the start and h is the **Manhattan distance** to the goal: `|row − goal_row| + |col − goal_col|`. The heap returns the cell with the smallest f, so the search is pulled toward the goal."));
  c.push(...await FIGURE(path.join(FIG, "astar_fgh.png"), "Figure 5. A* on the small grid: g, h and f for some cells. Green cells were explored; the orange line is the path.", 5.2));
  c.push(P("**Why the path is still the shortest.** Manhattan distance never overestimates the true remaining distance on a 4-direction grid, because each move changes the row or the column by exactly 1 (the heuristic is **admissible**). It is also **consistent**: after one move, h changes by at most 1. With a consistent heuristic, A* never needs to reopen a finished cell and returns a shortest path."));
  c.push(...await FIGURE(path.join(FIG, "search_compare.png"), "Figure 6. The three searches on the same grid, produced with the project's own functions. Same path length 14; A* explores far fewer cells.", 6.6));
  c.push(TABLE(["Algorithm", "Cells explored (Figure 6)", "Path length"], [["BFS", "88", "14"], ["Dijkstra", "87", "14"], ["A*", "39", "14"]], [2, 3, 2]));
  c.push(P("**Complexity.** Worst case the same as Dijkstra, **O((V + E) log V)**, because a useless heuristic (h = 0) turns A* into Dijkstra. In practice, a good heuristic means far fewer cells: in the app's 20×20 demo (corner to corner) BFS explored 356 cells and A* 215, for the same 38-step path."));
  c.push(...await FIGURE(path.join(IMG, "search_astar.png"), "Figure 7. The Search tab in the app: A* exploration (green) and the final route (orange).", 4.6));

  // 7. Ordering
  c.push(H1("7. Pickup order for one robot"));
  c.push(H2("7.1 Nearest Neighbor"));
  c.push(P("**Idea.** A greedy rule: from where you are, go to the closest item you have not collected yet. Repeat. After the last item, go home. Distances are real path lengths from the chosen pathfinder, not straight lines."));
  c.push(...CODE([
    "NearestNeighbor(start, items):",
    "    current ← start;  order ← []",
    "    while items remain:",
    "        for each remaining item i: d[i] ← shortest_path(current, i)",
    "        pick the reachable item with the smallest d",
    "        append it to order;  current ← that item",
    "    add the path from current back to start",
  ]));
  c.push(...await FIGURE(path.join(FIG, "nearest_neighbor.png"), "Figure 8. First step from home H: A (4 steps) is closer than B (7) and C (9), so the robot goes to A first.", 4.6));
  c.push(P("**Complexity.** Choosing the first item needs k searches, the second k − 1, and so on: about k²/2 searches, so **O(k² · S)** time. Space is O(V) for one search at a time."));
  c.push(P("**Weakness.** A choice that is good now can force a long trip later. Nearest Neighbor gives a reasonable tour quickly but not the best one."));
  c.push(H2("7.2 2-opt improvement"));
  c.push(P("**Idea.** Take a tour and try to reverse one part of it. In a tour, a reversal replaces two legs with two new legs. If the legs crossed each other, the new legs do not cross and the tour gets shorter. Keep a reversal only if the whole tour becomes **strictly** shorter; repeat until no reversal helps (a **local optimum**)."));
  c.push(...await FIGURE(path.join(FIG, "two_opt.png"), "Figure 9. Reversing B…C removes the crossing: H→A→B→C→D→H becomes H→A→C→B→D→H.", 6.4));
  c.push(...CODE([
    "TwoOpt(order, D):                 # D = matrix of shortest-path distances",
    "    improved ← true",
    "    while improved:",
    "        improved ← false",
    "        for left in 0 .. k−2:",
    "            for right in left+1 .. k−1:",
    "                candidate ← order with order[left..right] reversed",
    "                if length(candidate) < length(order):",
    "                    order ← candidate;  improved ← true;  restart the scan",
  ]));
  c.push(P("**Distance matrix.** Before 2-opt starts, the distances between the start and every item, and between every pair of items, are computed once with the pathfinder. Afterwards, scoring a tour only reads numbers from this matrix."));
  c.push(P("**Complexity.** There are O(k²) (left, right) pairs. In our code, scoring a candidate tour reads k + 1 matrix entries and finds each item's row with a short linear search, which is O(k²) per candidate, so one full scan is **O(k⁴)**. The number of scans depends on the input. Space is **O(k²)** for the matrix."));
  c.push(P("**Result.** Benchmark warehouses, one robot: 20×20 no change (62 steps), 40×40 190 → 160 (−15.8%), 80×80 500 → 384 (−23.2%)."));

  // 8. Fleet
  c.push(H1("8. Several robots"));
  c.push(H2("8.1 Greedy insertion"));
  c.push(P("**Idea.** Items are added one by one. For each item p, try every position in every robot's tour (between each pair of consecutive stops, from the robot's start to its home). Inserting p between `prev` and `next` adds:"));
  c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 160 }, children: [new TextRun({ text: "added = d(prev, p) + d(p, next) − d(prev, next)", font: "Cambria Math", size: 26, bold: true, color: NAVY })] }));
  c.push(P("For each option we compute the new length of that robot's tour and then the **fleet finish**: the longest tour among all robots. We choose the option with the smallest fleet finish. Ties are broken by the smaller added distance, then the smaller robot number."));
  c.push(...await FIGURE(path.join(FIG, "greedy_insertion.png"), "Figure 10. Item p is cheaper for Robot 1 to add, but giving it to Robot 2 makes the whole job end earlier.", 6.2));
  c.push(TABLE(["Give p to", "Robot 1 tour", "Robot 2 tour", "Job ends at"], [["Robot 1", "12 + 2 = 14", "4", "14"], ["**Robot 2**", "12", "4 + 5 = 9", "**12**"]], [2, 2, 2, 2]));
  c.push(P("**Complexity.** For each of the k items we look at every slot of every robot, at most R + k slots in total, and each slot needs a few distances: **O(k · (R + k) · S)** time if distances are not cached. With the HashMap cache, each distance pair is searched only once. Space is **O(k²)** for the cache entries."));
  c.push(P("**Limitations.** The result depends on the order in which items are inserted and is not guaranteed to be optimal. It also ignores traffic, which is the job of the next step."));
  c.push(H2("8.2 Space-time A*"));
  c.push(P("**Idea.** Plan robots one at a time. A search state is **(cell, index of the next stop, tick)**. From a state, the robot can move to a free neighbour or wait, and both actions add one tick. When a robot reaches its next stop, the stop index increases. The search ends when all stops including home are done."));
  c.push(P("Robots planned earlier have **reservations**: the cell they occupy at every tick. A move is rejected if the target cell is reserved at the next tick, or if it would swap places with another robot (I go to your cell while you come to mine). A robot that has finished stays in its home cell, so later robots treat that cell as blocked for the rest of the plan."));
  c.push(...await FIGURE(path.join(FIG, "space_time.png"), "Figure 11. R1 was planned first and reserved the centre at tick 1, so R2 waits one tick and enters at tick 2.", 6.2));
  c.push(P("**Heuristic.** The Manhattan distance to the next stop plus the Manhattan distances between all remaining stops. It never overestimates, so each robot gets the earliest finishing route possible around the reservations."));
  c.push(P("**Repeated states.** A HashMap stores the earliest tick at which each (cell, stop) has been reached; arriving at the same state later is skipped. After the last reservation ends, waiting longer cannot help, so the tick is capped in the key."));
  c.push(P("**Robot order.** Planning order changes the result, so `FleetController` tries every order of the robots, longest tour first. With R ≤ 3 that is at most 3! = 6 orders. It keeps the schedule with the earliest finish, then the fewest steps."));
  c.push(P("**Complexity.** The search space is cells × ticks (times the number of stops), and each state is pushed into the heap: about **O(VT log(VT))** for one robot, **O(VT)** space. Over all orders, multiply by at most R! = 6."));
  c.push(NOTE("Honest limit", "planning one robot after another is not guaranteed to find the best joint plan for all robots, and in rare layouts (for example a robot blocking another's only corridor at home) it can fail to find a schedule. The app then shows a clear message."));
  c.push(...await FIGURE(path.join(IMG, "view2d.png"), "Figure 12. A three-robot plan on the 2D map; each colour is one robot's route.", 4.8));

  // 9. Complexity table
  c.push(H1("9. Complexity summary"));
  c.push(TABLE(["Operation", "Time", "Space", "Why"], [
    ["Queue enqueue / dequeue", "O(1)", "O(V)", "two indexes, no shifting"],
    ["Min-heap insert / extract-min", "O(log n)", "O(n)", "one path of a tree of height log n"],
    ["Hash map put / get", "O(1) average", "O(n)", "load factor kept ≤ 0.75"],
    ["BFS", "O(V + E)", "O(V)", "each cell and edge handled once"],
    ["Dijkstra", "O((V + E) log V)", "O(V + E)", "heap operation per relaxation"],
    ["A*", "O((V + E) log V) worst", "O(V + E)", "same as Dijkstra when h gives no help"],
    ["Nearest Neighbor", "O(k² · S)", "O(V)", "about k²/2 searches"],
    ["2-opt (one full scan)", "O(k⁴)", "O(k²)", "O(k²) pairs × O(k²) scoring"],
    ["Greedy insertion", "O(k · (R + k) · S)", "O(k²)", "every slot of every robot"],
    ["Space-time A* (one robot)", "O(VT log(VT))", "O(VT)", "states are (cell, tick)"],
  ], [2.4, 1.9, 1.1, 2.4]));
  c.push(P("On a grid, E ≤ 4V, so O(V + E) is the same as O(V). You can say either; the slides keep V + E because that is the textbook form."));

  // 10. Results
  c.push(H1("10. Experiments and results"));
  c.push(P("**Setup.** The benchmark uses seeded random warehouses (the same seed gives the same warehouse every time) of size 10×10, 20×20, 40×40 and 80×80. Each search is run three times and the mean time is reported. Times depend on the computer; the cell counts do not."));
  c.push(H2("Shortest-path search"));
  c.push(TABLE(["Grid", "BFS cells", "Dijkstra cells", "A* cells", "BFS ms", "Dijkstra ms", "A* ms"], [
    ["10×10", "95", "95", "70", "0.14", "0.19", "0.18"],
    ["20×20", "361", "361", "148", "0.53", "0.71", "0.41"],
    ["40×40", "1,410", "1,410", "524", "2.11", "2.96", "1.46"],
    ["80×80", "5,760", "5,760", "2,928", "9.06", "13.25", "8.91"],
  ], [1, 1, 1.2, 1, 1, 1.2, 1]));
  c.push(B("All three always found the same distance, as the theory says."));
  c.push(B("A* explored the fewest cells at every size; at 80×80, 2,928 instead of 5,760 (about 49% fewer)."));
  c.push(B("Dijkstra was the slowest: with equal move costs, the heap gives no benefit over BFS's queue and costs more per operation."));
  c.push(H2("Pickup order and fleet size"));
  c.push(TABLE(["Grid", "Nearest Neighbor", "NN + 2-opt", "Change"], [["20×20", "62", "62", "0%"], ["40×40", "190", "160", "−15.8%"], ["80×80", "500", "384", "−23.2%"]], [1.5, 2, 2, 1.5]));
  c.push(TABLE(["Robots (20×20 demo, 3 items)", "Job finished (tick)", "Total steps"], [["1", "68", "68"], ["2", "34", "42"], ["3", "34", "42"]], [3, 2, 2]));
  c.push(P("Two robots halve the finishing time but walk more in total. A third robot gives no further gain here because there are only three items and two robots already split them well."));
  c.push(...await FIGURE(path.join(IMG, "compare_algos.png"), "Figure 13. Compare tab: BFS, Dijkstra and A* side by side on the same layout and the same clock.", 6.4));

  // 11. Demo
  c.push(H1("11. Live demo plan"));
  c.push(H2("Before the presentation"));
  c.push(...NL([
    "Open PowerShell in the project folder and run `.venv\\Scripts\\Activate.ps1`, then `py app.py`.",
    "Open http://127.0.0.1:5000 in the browser. Check that the 3D view appears (the browser needs internet for Three.js).",
    "Keep this tab open. Do one test run so everything is loaded.",
  ]));
  c.push(H2("Demo steps"));
  c.push(TABLE(["#", "What to do", "What to say"], [
    ["1", "Layout: Demo. Pathfinder: A*. Click Plan, then Play.", "One robot collects three items with A* and returns home."],
    ["2", "Compare tab → Algorithms → select BFS, Dijkstra, A* → goal 'Far corner' → Run.", "Same path length, but A* finishes its search first because it explores fewer cells."],
    ["3", "Layout: Fleet · 3 robots. Tick 2-opt. Plan, Play. Optionally Follow R2.", "Three robots share the items; watch one wait so they never collide."],
    ["4", "During playback, choose the Obstacle tool and click on a robot's path.", "The robot replans from where it stands."],
    ["5", "Surround one item with obstacles and press Plan.", "The app reports that the item is unreachable instead of crashing."],
  ], [0.4, 3.5, 3.3]));
  c.push(H2("If something goes wrong"));
  c.push(B("3D view is blank: check the internet connection (the 3D library is loaded from the internet) and refresh."));
  c.push(B("Server stopped: run `py app.py` again and refresh the page."));
  c.push(B("No time: show only steps 1 and 4 and describe the rest using slides 7 and 11."));
  c.push(H2("Keyboard shortcuts"));
  c.push(P("`Space` play/pause · `S` one step · `R` reset · `P` plan · `V` switch 3D / 2D · `F` follow the next robot · `1`–`5` build tools."));

  // 12. AI
  c.push(H1("12. The optional AI assistant"));
  c.push(P("The AI tab is an extra feature and is not needed for the algorithms. Present it briefly and be clear that the planning itself is done by the algorithms above, not by the AI."));
  c.push(TABLE(["Provider type", "How it is found", "Notes"], [
    ["Local models", "Ollama on port 11434, LM Studio on 1234, llama.cpp / LocalAI on 8080, Jan on 1337", "Only models that are installed and running on that computer"],
    ["OpenCode", "The `opencode` program on PATH or in its usual install folders; models from `opencode models`", "Runs with the read-only agent in an empty temporary folder"],
    ["API key", "OpenAI, Anthropic, Gemini, OpenRouter, Groq, OpenCode Zen, custom URL", "Key typed in the tab (kept in the browser) or set as an environment variable"],
  ], [1.5, 3.4, 2.4]));
  c.push(P("**How a request works.** The message, any attached files and a short summary of the layout and plan are sent to the chosen model. Images (PNG, JPEG, WebP, GIF, up to 6 MB) are passed to models that can read images; text files such as CSV or JSON (up to 200 KB) are added to the message. The model answers in text and may return a list of actions (at most 25) taken from a fixed set of 22, defined in `src/ai/actions.py`. The server checks each action: known name, correct argument types, values in range and cells inside the grid. Invalid actions are dropped and reported. The browser then runs the valid ones in order, using the same functions as the buttons, and shows a ✓ or ✗ with a short result for each. With “Let the assistant act on its own” turned off, the list waits for Apply all or Dismiss."));
  c.push(TABLE(["Group", "Actions", "Example request"], [
    ["Layout", "new_layout, set_grid_size, place, erase, fill_rect, erase_rect, clear_layout, save_layout, load_layout", "\"Make a 30 × 30 aisle layout and put pickups at the cells in this CSV\""],
    ["Planning", "set_algorithm, set_two_opt, plan_route", "\"Plan with Dijkstra and 2-opt\""],
    ["Playback and view", "playback, set_speed, set_view, follow_robot, open_tab", "\"Play at 4 tiles per second and follow R2\""],
    ["Analysis", "run_search, compare, close_compare, run_benchmark, get_status", "\"Compare BFS and A* to the far corner\""],
  ], [1.4, 3.6, 2.3]));
  c.push(P("**Example.** The request \"Block row 2 from column 8 to 11, switch to the 2D map and replan with A*\" came back as three actions: `fill_rect` (obstacle, row 2, columns 8–11), `set_view` (2d) and `plan_route` (astar). Each was checked and run, and the card shows the result of each step."));
  c.push(...await FIGURE(path.join(IMG, "ai_panel_crop.png"), "Figure 14. The AI tab after one instruction: three actions run and checked.", 2.6));

  // 13. Testing
  c.push(H1("13. Testing"));
  c.push(P("Run all tests with `py -m unittest discover -s tests -v`. All 88 pass."));
  c.push(TABLE(["Test file", "Tests", "What it checks"], [
    ["test_data_structures.py", "4", "Queue FIFO order, empty and full queue; heap returns items in priority order"],
    ["test_hash_map_and_fleet_algorithms.py", "6", "HashMap put/get/resize; greedy insertion splits far-apart items and reports unreachable ones; space-time A*"],
    ["test_algorithms.py", "5", "BFS shortest path; Dijkstra and A* match BFS; unreachable goal; Nearest Neighbor visits all; 2-opt never makes a tour longer"],
    ["test_warehouse.py", "9", "Grid rules, vertex numbering, 4-direction neighbours, reachability"],
    ["test_fleet.py", "4", "A crossing robot waits; three robots collect every item once and return home; replanning"],
    ["test_services_storage.py", "8", "Planning, collecting, replanning after obstacles, optional 2-opt, SQLite storage"],
    ["test_benchmarks.py", "4", "Seeded scenarios and benchmark results"],
    ["test_web_api.py", "7", "Single and fleet plans, replanning mid-route, unreachable item, search and compare agree, layouts"],
    ["test_assistant.py", "11", "Original OpenAI assistant: tool definitions and validation"],
    ["test_ai_actions.py", "13", "Every action is validated; bad ones are refused; several actions per reply; image and text attachments for each provider type"],
    ["test_ai_providers.py", "17", "Model discovery, keys, chat routing (all mocked)"],
  ], [3.1, 0.7, 3.4]));

  // 14. Q&A
  c.push(H1("14. Likely questions and answers"));
  const qa = [
    ["Why model the warehouse as a graph?", "Because then the movement problem becomes a standard shortest-path problem: free cells are vertices and legal moves are edges with cost 1. We can then use and compare known algorithms."],
    ["Where is BFS implemented? Show us.", "`src/algorithms/bfs.py`. It uses our `Queue` from `src/data_structures/queue.py`, keeps `visited`, `parent` and `distance` arrays indexed by vertex number, stops when the goal is dequeued, and rebuilds the path from `parent`."],
    ["Why does BFS give the shortest path?", "It processes cells in increasing distance order because the queue is first-in first-out. When all moves cost 1, the first time a cell is reached is via a shortest path."],
    ["Why do you need Dijkstra if BFS gives the same answer?", "On our grid moves cost the same, so they agree. Dijkstra is the general method if moves had different costs, for example slower zones. We include it to compare and because the planners accept any of the three."],
    ["Is Manhattan distance admissible? Why?", "Yes. A robot moves one row or one column per step, so it needs at least |Δrow| + |Δcol| steps. The heuristic never overestimates, so A* returns a shortest path. It is also consistent because one move changes it by at most 1."],
    ["When would A* be no better than Dijkstra?", "When the heuristic gives no information, for example if h = 0, or when walls force the path far away from the straight direction. Worst-case complexity is the same."],
    ["Why use a heap and not sort a list each time?", "Sorting each time costs O(n log n) per step. The heap gives the minimum in O(log n) per insert or removal."],
    ["What is the complexity of 2-opt and why O(k⁴)?", "One full scan tries O(k²) pairs. In our code scoring a candidate tour reads the matrix with a linear position lookup, so each score is O(k²). That gives O(k⁴) per scan. It could be reduced to O(k²) per scan by computing only the change of the two edges, but k is small in our use."],
    ["Is your result optimal?", "No, and we do not claim that. Nearest Neighbor, 2-opt and greedy insertion are heuristics. Shortest paths between two cells are exact, but the order of items and the split between robots are good, not guaranteed best. Finding the true optimum is NP-hard (it contains the travelling salesman problem)."],
    ["How do you prevent collisions?", "Space-time A*. Each robot's plan reserves its cell at each tick. Later robots cannot enter a reserved cell at that tick and cannot swap with another robot. Robots may wait. The tests check that no two robots share a cell or swap in any plan."],
    ["What happens with more than 3 robots?", "The code tries all robot orders, which is R!. For 3 robots that is 6, but for 8 robots it would be 40,320, so we would need a fixed priority rule or a smarter multi-agent planner such as conflict-based search."],
    ["What happens if an item cannot be reached?", "The pathfinder returns no path, greedy insertion reports which item is unreachable, and the app shows a message. There is a test for this."],
    ["Why cache distances?", "The ordering algorithms ask for the same pair of cells many times. Caching in the HashMap makes each pair cost one search instead of many."],
    ["Which libraries did you use?", "Flask for the web server, Three.js for 3D drawing, SQLite for saving layouts, and Python's unittest. The data structures and planning algorithms are in our own modules under `src/` and are explained in this guide."],
    ["How did you measure time?", "With Python's `perf_counter` around each search, three runs per warehouse, reporting the mean. Times depend on the computer, so we focus on the trend and on explored cells, which do not depend on the computer."],
    ["What does the AI do? Does it plan the routes?", "No. The routes always come from our algorithms. The AI can only pick actions from a fixed list (build a layout, place items, plan, play, compare and so on). Every action is checked by the server before the browser runs it, and automatic mode can be turned off so each change needs an Apply click."],
  ];
  for (const [q, a] of qa) {
    c.push(new Paragraph({ keepNext: true, spacing: { before: 160, after: 60 }, children: [new TextRun({ text: "Q: " + q, bold: true, color: NAVY })] }));
    c.push(P("A: " + a));
  }

  // 15. Scripts
  c.push(H1("15. Speaker scripts"));
  c.push(P("These are the same scripts as in the slide notes and in the separate handout. Words in [brackets] are instructions, not text to say."));
  for (let sp = 1; sp <= 5; sp++) c.push(...scriptSection(sp));

  // 16. Glossary
  c.push(H1("16. Glossary"));
  c.push(TABLE(["Term", "Meaning"], [
    ["Vertex / edge", "A free cell / a legal move between two neighbouring free cells"],
    ["Heuristic", "An estimate of the remaining cost (here, Manhattan distance)"],
    ["Admissible", "A heuristic that never overestimates the true remaining cost"],
    ["Consistent", "h(n) ≤ cost(n, m) + h(m) for every move n → m"],
    ["Relaxation", "Updating a neighbour's cost when a cheaper path to it is found"],
    ["Makespan", "The tick at which the last robot finishes"],
    ["Tick", "One time step; each robot moves or waits once per tick"],
    ["Reservation", "A cell booked by an already planned robot at a given tick"],
    ["Local optimum", "A tour that no single 2-opt reversal can shorten"],
    ["Load factor", "Number of entries divided by number of buckets in the HashMap"],
  ], [2, 5.2]));

  const guide = new Document({
    creator: "RouteWise team", title: "RouteWise presentation preparation guide",
    styles, numbering: numbering(), features: { updateFields: true },
    sections: [{ properties: pageSetup, headers: header("RouteWise · Presentation preparation guide"), footers: footer(), children: c }],
  });
  fs.writeFileSync(path.join(OUTDIR, "RouteWise_Preparation_Guide.docx"), await Packer.toBuffer(guide));

  // ================= Scripts handout =================
  const sc = [];
  sc.push(new Paragraph({ style: "Title", children: [new TextRun("RouteWise speaker scripts")] }));
  sc.push(P("Five speakers, 18 slides, about 17 minutes plus the demo. Words in [brackets] are instructions. Fill in your name next to your part.", { run: { color: MUTED } }));
  sc.push(TABLE(["Speaker", "Slides", "Topic", "Time"], SCRIPT.speakers.map((s) => [`Speaker ${s.id}`, s.slides, s.topic, `${s.minutes} min`]), [1.2, 0.9, 4.2, 0.8]));
  for (let sp = 1; sp <= 5; sp++) {
    const part = scriptSection(sp);
    part[0] = new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun(`Speaker ${sp}: ${SCRIPT.speakers[sp - 1].topic}`)] });
    sc.push(...part);
  }
  numRef = 0;
  const scripts = new Document({
    creator: "RouteWise team", title: "RouteWise speaker scripts", styles, numbering: numbering(),
    sections: [{ properties: pageSetup, headers: header("RouteWise · Speaker scripts"), footers: footer(), children: sc }],
  });
  fs.writeFileSync(path.join(OUTDIR, "RouteWise_Speaker_Scripts.docx"), await Packer.toBuffer(scripts));
  console.log("docs written");
})().catch((e) => { console.error(e); process.exit(1); });
