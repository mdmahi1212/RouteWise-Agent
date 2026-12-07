// RouteWise presentation, second design: plain academic layout, real screenshots
// and figures, modest wording. Objects named "aN_..." are animated afterwards
// (group N appears after group N-1) by animate.ps1.
const path = require("path");
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const IMG = path.join(__dirname, "img");
const FIG = path.join(__dirname, "doc_img");
const OUT = process.argv[2] || path.join(__dirname, "RouteWise_Presentation_v2.pptx");

const THEME = {
  name: "RouteWise",
  headFontFace: "Segoe UI Semibold",
  bodyFontFace: "Segoe UI",
  colors: {
    dk1: "1B2230", lt1: "FFFFFF", dk2: "14315F", lt2: "F3F5F8",
    accent1: "E8590C", accent2: "1C7ED6", accent3: "0CA678", accent4: "7048E8",
    accent5: "1F4F99", accent6: "F59F00", hlink: "1C6ED6", folHlink: "7048E8",
  },
};
const HEX = THEME.colors;
const MUTED = "5E6877";
const RULE = "D5DAE1";
const ALGO = { bfs: "1C7ED6", dijkstra: "7048E8", astar: "0CA678" };

const size = async (p) => { const m = await sharp(p).metadata(); return m.height / m.width; };

(async () => {
  await sharp(path.join(IMG, "ai_panel.png")).metadata();
  {
    const src = path.join(IMG, "ai_panel.png");
    const top = await sharp(src).extract({ left: 0, top: 270, width: 680, height: 900 }).toBuffer();
    const chat = await sharp(src).extract({ left: 0, top: 1630, width: 680, height: 98 }).toBuffer();
    await sharp({ create: { width: 680, height: 998, channels: 3, background: "#ffffff" } })
      .composite([{ input: top, left: 0, top: 0 }, { input: chat, left: 0, top: 900 }]).png().toFile(path.join(IMG, "ai_panel_crop.png"));
  }
  // Search screenshots: keep the map, drop the legend strip.
  for (const n of ["search_bfs", "search_astar"]) {
    await sharp(path.join(IMG, n + ".png")).extract({ left: 230, top: 60, width: 1140, height: 1120 }).toFile(path.join(IMG, n + "_crop.png"));
  }
  await sharp(path.join(IMG, "view3d.png")).extract({ left: 160, top: 40, width: 1500, height: 1450 }).toFile(path.join(IMG, "view3d_crop.png"));

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.title = "RouteWise: Warehouse Robot Routing";
  pres.subject = "Design and Analysis of Algorithms term project";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const SCRIPT = require("./scripts.js");
  const allSlides = [];
  const addSlide0 = pres.addSlide.bind(pres);
  pres.addSlide = (o) => { const sl = addSlide0(o); allSlides.push(sl); return sl; };

  pres.defineSlideMaster({
    title: "Title",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.75, y: 2.2, w: 6.0, h: 1.1, fontSize: 50, bold: true, color: C.background1, margin: 0, valign: "top", align: "left" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.75, y: 3.35, w: 5.8, h: 0.9, fontSize: 20, color: "D0DBEC", margin: 0, valign: "top" }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "Content",
    background: { color: C.background1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 12.1, h: 0.7, fontSize: 30, bold: true, color: C.text2, margin: 0, valign: "middle", align: "left" }, text: "" } },
      { placeholder: { options: { name: "lead", type: "body", x: 0.6, y: 1.13, w: 12.1, h: 0.42, fontSize: 15, color: MUTED, margin: 0, valign: "top" }, text: "" } },
      { line: { x: 0.6, y: 6.95, w: 12.1, h: 0, line: { color: RULE, width: 0.75 } } },
      { placeholder: { options: { name: "section", type: "body", x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: "8C95A3", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 12.1, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: "8C95A3", align: "right", margin: 0 },
  });
  pres.defineSlideMaster({
    title: "Closing",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 12.1, h: 0.7, fontSize: 30, bold: true, color: C.background1, margin: 0, valign: "middle", align: "left" }, text: "" } },
      { placeholder: { options: { name: "lead", type: "body", x: 0.6, y: 1.13, w: 12.1, h: 0.42, fontSize: 15, color: "D0DBEC", margin: 0, valign: "top" }, text: "" } },
    ],
    slideNumber: { x: 12.1, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: "9FB3D1", align: "right", margin: 0 },
  });

  // ---------- helpers: every object can join an animation group ----------
  let group = 0, seq = 0;
  const g = (n) => { group = n; };
  const nm = () => (group ? { objectName: `a${group}_${++seq}` } : {});
  const T = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top", ...o, ...nm() });
  const R = (s, shape, o) => s.addShape(shape, { ...o, ...nm() });
  const I = (s, o) => s.addImage({ ...o, ...nm() });
  const frame = (s, x, y, w, h) => R(s, pres.shapes.RECTANGLE, { x, y, w, h, fill: { type: "none" }, line: { color: RULE, width: 0.75 } });
  const img = async (s, file, x, y, w, border = true) => {
    const h = w * await size(file);
    I(s, { path: file, x, y, w, h });
    if (border) frame(s, x, y, w, h);
    return h;
  };
  const hline = (s, x, y, w, color = RULE) => R(s, pres.shapes.LINE, { x, y, w, h: 0, line: { color, width: 0.75 } });
  const vline = (s, x, y, h, color = RULE) => R(s, pres.shapes.LINE, { x, y, w: 0, h, line: { color, width: 0.75 } });
  const line = (s, x1, y1, x2, y2, color, width = 2, opts = {}) => R(s, pres.shapes.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.max(0.001, Math.abs(x2 - x1)), h: Math.max(0.001, Math.abs(y2 - y1)),
    flipH: x2 < x1, flipV: y2 < y1, line: { color, width, endArrowType: opts.arrow ? "triangle" : undefined, dashType: opts.dash },
  });
  const node = (s, label, cx, cy, d, fill, fg = "FFFFFF", fs = 12) => {
    R(s, pres.shapes.OVAL, { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color: fill }, line: { color: "FFFFFF", width: 1.25 } });
    T(s, label, { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fontSize: fs, bold: true, color: fg, align: "center", valign: "middle" });
  };
  const head = (s, title, lead, section) => {
    group = 0;
    s.addText(title, { placeholder: "title" });
    if (lead) s.addText(lead, { placeholder: "lead" });
    if (section) s.addText("RouteWise  ·  " + section, { placeholder: "section" });
  };
  const cplx = (s, time, space, x, y, w = 5.5, color = C.text2) => T(s, [
    { text: "Time  ", options: { color: MUTED } }, { text: time, options: { bold: true, color } },
    { text: "      Space  ", options: { color: MUTED } }, { text: space, options: { bold: true, color } },
  ], { x, y, w, h: 0.32, fontSize: 14 });
  const numbered = (s, items, x, y, w, gap, fs = 14, color = C.accent1) => items.forEach(([t, d], i) => {
    const yy = y + i * gap;
    T(s, String(i + 1), { x, y: yy, w: 0.35, h: 0.35, fontSize: 20, bold: true, color });
    T(s, t, { x: x + 0.45, y: yy, w: w - 0.45, h: 0.32, fontSize: fs + 1, bold: true, color: C.text2 });
    if (d) T(s, d, { x: x + 0.45, y: yy + 0.32, w: w - 0.45, h: gap - 0.36, fontSize: fs - 1.5, color: MUTED });
  });
  const tableOpts = { fontSize: 13, color: C.text1, valign: "middle", border: { type: "solid", pt: 0.75, color: RULE }, margin: [0, 0.1, 0, 0.1] };
  const th = (t) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: "E9EDF3" } } });
  const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt" };
  const chartFrame = {
    ...chartText,
    catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E6E9EE", size: 0.5 }, catGridLine: { style: "none" },
    catAxisLineShow: true, catAxisLineColor: "C9CED6", valAxisLineShow: false,
    showTitle: true, titleFontSize: 14, titleColor: "1B2230", titleBold: true,
    showLegend: true, legendPos: "b", legendFontSize: 12, legendColor: "1B2230",
    showValue: true, dataLabelFontSize: 10, dataLabelColor: "1B2230",
  };
  const chart = (s, type, data, o) => s.addChart(type, data, { ...o, ...nm() });

  // ================= 1. Title =================
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "Title", sectionTitle: "Introduction" });
  s.addText("RouteWise", { placeholder: "title" });
  s.addText("Route planning for warehouse robots", { placeholder: "body" });
  g(1);
  I(s, { path: path.join(IMG, "view3d_crop.png"), x: 7.05, y: 0, w: 6.283, h: 7.5, sizing: { type: "cover", w: 6.283, h: 7.5 } });
  g(2);
  T(s, "Shortest paths, pickup order and collision-free movement for up to three robots, shown in a 3D and 2D simulator.", { x: 0.75, y: 4.35, w: 5.6, h: 0.9, fontSize: 15, color: "D0DBEC" });
  T(s, "Design and Analysis of Algorithms  ·  Term project  ·  Team of 5", { x: 0.75, y: 6.6, w: 6, h: 0.35, fontSize: 12, color: "9FB3D1" });

  // ================= 2. Team =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Introduction" });
  head(s, "Team", "Who presents what", "Introduction");
  const rows = [[th("#"), th("Name"), th("Student ID"), th("Responsibility")]];
  for (let i = 1; i <= 5; i++) rows.push([{ text: String(i), options: { bold: true, color: C.accent1, align: "center" } }, "", "", ""]);
  g(1);
  s.addTable(rows, { x: 0.6, y: 1.9, w: 12.1, colW: [0.8, 3.7, 2.4, 5.2], rowH: [0.48, 0.78, 0.78, 0.78, 0.78, 0.78], ...tableOpts, fontSize: 14, ...nm() });

  // ================= 3. Overview =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Introduction" });
  head(s, "What RouteWise does", "A browser simulator: robots collect warehouse orders and return to their home cells", "Overview");
  g(1);
  await img(s, path.join(IMG, "app_full.png"), 0.6, 1.85, 7.4);
  T(s, "The running app: editing and planning controls on the left, the 3D warehouse in the middle, results on the right", { x: 0.6, y: 6.08, w: 7.4, h: 0.5, fontSize: 11, color: MUTED });
  const ov = [
    ["Build a warehouse", "Grids from 10×10 to 40×40 with shelves, obstacles, pickups and robot homes."],
    ["Plan the job", "BFS, Dijkstra or A* for paths; Nearest Neighbor, 2-opt and greedy insertion for order."],
    ["Watch it run", "3D view, 2D map and a follow camera. Obstacles added mid-run trigger replanning."],
    ["Compare", "Two or three algorithms side by side on the same layout."],
  ];
  ov.forEach(([t, d], i) => {
    g(2 + i);
    const y = 1.85 + i * 1.08;
    T(s, t, { x: 8.45, y, w: 4.25, h: 0.32, fontSize: 15, bold: true, color: C.text2 });
    T(s, d, { x: 8.45, y: y + 0.33, w: 4.25, h: 0.62, fontSize: 12.5, color: MUTED });
    if (i < ov.length - 1) hline(s, 8.45, y + 0.99, 4.25);
  });

  // ================= 4. Problem =================
  pres.addSection({ title: "Problem and design" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Problem and design" });
  head(s, "The problem", "The warehouse floor is a grid graph: free cells are vertices, moves to the 4 neighbours are edges of cost 1", "Problem");
  g(1);
  await img(s, path.join(FIG, "grid_graph.png"), 0.6, 1.85, 5.6, false);
  g(2);
  T(s, "Three questions, each built on the previous one", { x: 6.75, y: 1.85, w: 5.95, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  const pr = [
    ["Shortest path", "Which cells connect two stops?", "BFS, Dijkstra, A*"],
    ["Pickup order", "In what order should one robot visit its stops?", "Nearest Neighbor, 2-opt"],
    ["Fleet", "Who collects each item, and when does each robot move?", "Greedy insertion, space-time A*"],
  ];
  pr.forEach(([t, q, m], i) => {
    g(3 + i);
    const y = 2.4 + i * 0.95;
    T(s, String(i + 1), { x: 6.75, y, w: 0.35, h: 0.35, fontSize: 20, bold: true, color: C.accent1 });
    T(s, [{ text: t + "  ", options: { bold: true, color: C.text2 } }, { text: q }], { x: 7.2, y, w: 5.5, h: 0.35, fontSize: 13.5, fit: "shrink" });
    T(s, m, { x: 7.2, y: y + 0.38, w: 5.5, h: 0.3, fontSize: 12.5, color: MUTED, italic: true });
  });
  g(6);
  hline(s, 6.75, 5.35, 5.95);
  T(s, [
    { text: "Goal  ", options: { bold: true, color: C.accent1 } },
    { text: "finish the whole job as early as possible (the tick when the last robot is home).", options: { breakLine: true } },
    { text: "Rules  ", options: { bold: true, color: C.accent1 } },
    { text: "every item collected once; two robots never share a cell or swap places; robots may wait." },
  ], { x: 6.75, y: 5.5, w: 5.95, h: 1.2, fontSize: 13, paraSpaceAfter: 6 });

  // ================= 5. System design =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Problem and design" });
  head(s, "System design", "The browser draws; a Python server does the planning and returns routes to animate", "Design");
  g(1);
  await img(s, path.join(FIG, "pipeline.png"), 0.6, 1.85, 12.1, false);
  g(2);
  T(s, "Supporting data structures", { x: 0.6, y: 4.2, w: 6, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  s.addTable([
    [th("Structure"), th("Implementation"), th("Used by"), th("Cost")],
    ["Queue", "Circular array, first in first out", "BFS frontier", "enqueue / dequeue O(1)"],
    ["MinHeap", "Binary heap stored in an array", "Dijkstra, A*, space-time A*", "insert / extract-min O(log n)"],
    ["HashMap", "Buckets with separate chaining", "Distance cache, visited states", "put / get O(1) average"],
  ], { x: 0.6, y: 4.65, w: 12.1, colW: [1.7, 3.8, 3.4, 3.2], rowH: 0.45, ...tableOpts, ...nm() });

  // ================= 6. BFS & Dijkstra =================
  pres.addSection({ title: "Shortest paths" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Shortest paths" });
  head(s, "BFS and Dijkstra", "Both find shortest paths; on our grid every move costs 1, so they return the same distance", "Shortest paths");
  g(1);
  T(s, "Breadth-first search", { x: 0.6, y: 1.85, w: 5.8, h: 0.4, fontSize: 18, bold: true, color: ALGO.bfs });
  await img(s, path.join(FIG, "bfs_rings.png"), 1.1, 2.35, 4.0, false);
  g(2);
  T(s, "A queue expands cells ring by ring. The first time a cell is reached is its shortest distance.", { x: 0.6, y: 5.6, w: 5.8, h: 0.6, fontSize: 13 });
  cplx(s, "O(V + E)", "O(V)", 0.6, 6.3, 5.8, ALGO.bfs);
  g(3);
  vline(s, 6.67, 1.9, 4.85);
  T(s, "Dijkstra's algorithm", { x: 6.95, y: 1.85, w: 5.75, h: 0.4, fontSize: 18, bold: true, color: ALGO.dijkstra });
  const cx0 = 9.8, y0 = 3.0, d = 0.5;
  const pts = [[cx0, y0, "3"], [cx0 - 1.2, y0 + 0.8, "5"], [cx0 + 1.2, y0 + 0.8, "4"], [cx0 - 1.75, y0 + 1.6, "8"], [cx0 - 0.65, y0 + 1.6, "6"], [cx0 + 0.65, y0 + 1.6, "7"], [cx0 + 1.75, y0 + 1.6, "9"]];
  for (const [a, b] of [[0, 1], [0, 2], [1, 3], [1, 4], [2, 5], [2, 6]]) line(s, pts[a][0], pts[a][1], pts[b][0], pts[b][1], "B8BFCB", 1.25);
  pts.forEach(([x, y, t], k) => node(s, t, x, y, d, k === 0 ? ALGO.dijkstra : "C8BCF5", k === 0 ? "FFFFFF" : C.text2));
  T(s, "next: the cell with cost 3", { x: cx0 + 0.4, y: y0 - 0.5, w: 2.4, h: 0.3, fontSize: 12, italic: true, color: ALGO.dijkstra });
  T(s, "Numbers are known costs inside the min-heap", { x: 6.95, y: 4.95, w: 5.7, h: 0.3, fontSize: 11, color: MUTED });
  g(4);
  T(s, "A min-heap always gives the cheapest unfinished cell; its neighbours' costs are then updated (relaxed). Also works when moves have different costs.", { x: 6.95, y: 5.35, w: 5.75, h: 0.85, fontSize: 13 });
  cplx(s, "O((V + E) log V)", "O(V)", 6.95, 6.3, 5.75, ALGO.dijkstra);

  // ================= 7. A* =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Shortest paths" });
  head(s, "A*: searching toward the goal", "Same path length as BFS, fewer cells explored. Real search screenshots from the app, 20×20 demo layout", "Shortest paths");
  g(1);
  T(s, "f(n) = g(n) + h(n)", { x: 0.6, y: 1.9, w: 4.0, h: 0.6, fontSize: 28, bold: true, color: C.text2, fontFace: "Cambria Math" });
  T(s, [
    { text: "g(n)  ", options: { bold: true, color: ALGO.astar } }, { text: "steps from the start to n", options: { breakLine: true } },
    { text: "h(n)  ", options: { bold: true, color: ALGO.astar } }, { text: "Manhattan distance |Δrow| + |Δcol| to the goal" },
  ], { x: 0.6, y: 2.6, w: 4.0, h: 0.95, fontSize: 13.5, paraSpaceAfter: 4 });
  g(2);
  T(s, "The heuristic never overestimates (each move changes it by at most 1), so the path A* returns is still a shortest one.", { x: 0.6, y: 3.75, w: 4.0, h: 1.2, fontSize: 13.5 });
  cplx(s, "O((V + E) log V)", "O(V)", 0.6, 5.1, 4.0, ALGO.astar);
  const sw = 3.85;
  g(3);
  const sh = await img(s, path.join(IMG, "search_bfs_crop.png"), 4.85, 1.85, sw);
  T(s, [{ text: "BFS  ", options: { bold: true, color: ALGO.bfs } }, { text: "356 cells explored · 38 steps" }], { x: 4.85, y: 1.9 + sh, w: sw, h: 0.3, fontSize: 12.5 });
  g(4);
  await img(s, path.join(IMG, "search_astar_crop.png"), 8.85, 1.85, sw);
  T(s, [{ text: "A*  ", options: { bold: true, color: ALGO.astar } }, { text: "215 cells explored · 38 steps" }], { x: 8.85, y: 1.9 + sh, w: sw, h: 0.3, fontSize: 12.5 });

  // ================= 8. Nearest Neighbor =================
  pres.addSection({ title: "Pickup order" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Pickup order" });
  head(s, "Nearest Neighbor: a first pickup order", "The shortest-path search measures distances; Nearest Neighbor decides which pickup comes next", "Pickup order");
  g(1);
  numbered(s, [
    ["Start at the robot's cell", ""],
    ["Measure every remaining pickup", "using the selected pathfinder"],
    ["Go to the closest one", "then repeat from there"],
    ["Return home", "after the last pickup"],
  ], 0.6, 1.95, 5.3, 0.8);
  g(2);
  hline(s, 0.6, 5.3, 5.3);
  T(s, "Simple and fast, but an early greedy choice can leave a long last leg. That is what 2-opt fixes next.", { x: 0.6, y: 5.45, w: 5.3, h: 0.7, fontSize: 13 });
  cplx(s, "O(k² · S)", "O(V)", 0.6, 6.3, 5.3);
  g(3);
  const nnh = await img(s, path.join(FIG, "nearest_neighbor.png"), 6.8, 1.95, 5.6, false);
  T(s, "First step from home H: A is 4 steps away, B 7, C 9, so the robot goes to A and measures again from there.", { x: 6.45, y: 2.05 + nnh, w: 6.25, h: 0.6, fontSize: 12, color: MUTED });

  // ================= 9. 2-opt =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Pickup order" });
  head(s, "2-opt: removing crossing legs", "Reverse a part of the tour; keep the change only if the whole tour gets shorter", "Pickup order");
  g(1);
  await img(s, path.join(FIG, "two_opt.png"), 0.9, 1.8, 11.5, false);
  const opt = [
    ["Rule", "Try every pair of positions, reverse the stops between them, and accept only a strictly shorter tour. Stop when no reversal helps."],
    ["Input", "Distances between stops come from the cached shortest paths, so each candidate tour is cheap to score."],
    ["Result in our tests", "80×80 warehouse: 500 → 384 steps (−23%). Small tours often stay the same."],
  ];
  opt.forEach(([t, d2], i) => {
    g(2 + i);
    const x = 0.6 + i * 4.1;
    if (i) vline(s, x - 0.2, 5.75, 1.0);
    T(s, t, { x, y: 5.7, w: 3.8, h: 0.3, fontSize: 14, bold: true, color: C.text2 });
    T(s, d2, { x, y: 6.02, w: 3.8, h: 0.8, fontSize: 12 });
  });

  // ================= 10. Greedy insertion =================
  pres.addSection({ title: "Fleet" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Fleet" });
  head(s, "Greedy insertion: sharing pickups between robots", "Each pickup is tried in every position of every robot's tour; the choice that ends the job earliest wins", "Fleet");
  g(1);
  T(s, [
    { text: "added distance = ", options: { color: MUTED } },
    { text: "d(prev, p) + d(p, next) − d(prev, next)", options: { bold: true, color: C.text2 } },
  ], { x: 0.6, y: 1.85, w: 12.1, h: 0.5, fontSize: 20, fontFace: "Cambria Math" });
  g(2);
  await img(s, path.join(FIG, "greedy_insertion.png"), 0.6, 2.55, 7.2, false);
  g(3);
  const g1 = {}, g2 = { fill: { color: "E6F6F0" } };
  s.addTable([
    [th("Give p to"), th("Robot 1"), th("Robot 2"), th("Job ends")],
    [{ text: "Robot 1", options: { bold: true } }, "12 + 2 = 14", "4", "14"],
    [{ text: "Robot 2", options: { bold: true, color: "087F5B", ...g2 } }, { text: "12", options: g2 }, { text: "4 + 5 = 9", options: g2 }, { text: "12", options: { bold: true, color: "087F5B", ...g2 } }],
  ], { x: 8.2, y: 2.75, w: 4.5, colW: [1.2, 1.15, 1.15, 1.0], rowH: 0.45, ...tableOpts, ...nm() });
  g(4);
  T(s, "Robot 2 walks further, but the job ends 2 ticks earlier, so it gets the item.", { x: 8.2, y: 4.3, w: 4.5, h: 0.7, fontSize: 13, bold: true, color: C.text2 });
  T(s, "Ties: smaller added distance, then lower robot number. Traffic is ignored here; space-time A* deals with it.", { x: 8.2, y: 5.1, w: 4.5, h: 0.9, fontSize: 12, color: MUTED });
  cplx(s, "O(k · (R + k) · S)", "O(k²)", 0.6, 6.35, 6);

  // ================= 11. Space-time A* =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "Fleet" });
  head(s, "Space-time A*: avoiding collisions", "Robots are planned one after another; each one books its cells for each tick, and later robots plan around them", "Fleet");
  g(1);
  const sth = await img(s, path.join(FIG, "space_time.png"), 0.6, 1.95, 7.3, false);
  g(6);
  T(s, "R1 was planned first and booked the centre for tick 1, so R2's search sees that cell as blocked at tick 1. Waiting one tick is its cheapest legal move.", { x: 0.6, y: 2.15 + sth, w: 7.3, h: 0.8, fontSize: 13 });
  const st = [
    ["State", "(cell, next stop, tick)"],
    ["Moves", "step to a free neighbour, or wait one tick"],
    ["Blocked", "a cell booked at that tick, or a head-on swap"],
    ["Robot order", "all orders are tried (at most 3! = 6); the earliest finish is kept"],
  ];
  st.forEach(([t, d2], i) => {
    g(2 + i);
    const y = 1.9 + i * 0.95;
    T(s, t, { x: 8.35, y, w: 4.35, h: 0.3, fontSize: 15, bold: true, color: C.text2 });
    T(s, d2, { x: 8.35, y: y + 0.32, w: 4.35, h: 0.5, fontSize: 12.5, color: MUTED });
    if (i < st.length - 1) hline(s, 8.35, y + 0.85, 4.35);
  });
  g(7);
  cplx(s, "O(VT log(VT)) per robot", "O(VT)", 0.6, 6.35, 7, C.accent1);
  T(s, "T = number of ticks in the plan", { x: 8.35, y: 6.38, w: 4.35, h: 0.3, fontSize: 11, color: MUTED });

  // ================= 12. System =================
  pres.addSection({ title: "System and results" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "How the pieces work together", "One click on Plan runs the whole chain; the result is a list of cells per robot, one per tick", "System");
  g(1);
  const vh = await img(s, path.join(IMG, "view2d.png"), 0.6, 1.85, 5.6);
  T(s, "2D map of a three-robot plan", { x: 0.6, y: 1.9 + vh, w: 5.6, h: 0.3, fontSize: 11, color: MUTED });
  const flow = [
    ["Configure", "shelves, obstacles, pickups, 1–3 robot homes, algorithm"],
    ["Plan", "grid → graph, cached distances, pickups assigned"],
    ["Schedule", "space-time A* produces collision-free moves"],
    ["Play", "3D or 2D animation; the camera can follow a robot"],
    ["Replan", "an obstacle added mid-run: robots replan from where they are"],
  ];
  flow.forEach(([t, d2], i) => {
    g(2 + i);
    const y = 1.9 + i * 0.9;
    T(s, String(i + 1), { x: 6.75, y, w: 0.35, h: 0.35, fontSize: 20, bold: true, color: i === 4 ? C.accent1 : C.text2 });
    T(s, t, { x: 7.2, y, w: 5.5, h: 0.32, fontSize: 15, bold: true, color: C.text2 });
    T(s, d2, { x: 7.2, y: y + 0.32, w: 5.5, h: 0.45, fontSize: 12.5, color: MUTED });
  });

  // ================= 13. AI =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "AI assistant (optional feature)", "A chat tab that answers questions and can operate the app; files and images can be attached", "System");
  const prov = [
    ["Local models", "Ollama, LM Studio, llama.cpp / LocalAI, Jan. Found by checking their usual local ports."],
    ["OpenCode", "If the OpenCode CLI is installed, its model list is read. It runs read-only in an empty folder."],
    ["API key", "OpenAI, Anthropic, Gemini, OpenRouter, Groq, OpenCode Zen or a custom URL. The key stays in the browser."],
  ];
  prov.forEach(([t, d2], i) => {
    g(1 + i);
    const y = 1.9 + i * 1.05;
    T(s, t, { x: 0.6, y, w: 8.4, h: 0.32, fontSize: 15, bold: true, color: C.text2 });
    T(s, d2, { x: 0.6, y: y + 0.33, w: 8.4, h: 0.6, fontSize: 13, color: MUTED });
    hline(s, 0.6, y + 0.93, 8.4);
  });
  g(4);
  T(s, "How a request works", { x: 0.6, y: 5.15, w: 8.4, h: 0.32, fontSize: 15, bold: true, color: C.text2 });
  T(s, "Message (+ attached files) and a summary of the layout → model → answer and a list of actions from a fixed set of 22 (build layout, place, plan, play, compare…) → server checks each one → browser runs them in order, or waits for Apply.", { x: 0.6, y: 5.5, w: 8.4, h: 0.9, fontSize: 13 });
  g(5);
  await img(s, path.join(IMG, "ai_panel_crop.png"), 9.6, 1.85, 3.1);

  // ================= 14. Complexity =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "Time and space complexity", "V = cells, E ≤ 4V moves, k = pickups, R = robots (≤ 3), S = one shortest-path search, T = ticks", "Analysis");
  const cx = [
    ["Queue enqueue / dequeue", "O(1)", "O(V)"],
    ["Min-heap insert / extract-min", "O(log n)", "O(n)"],
    ["Hash map put / get", "O(1) average", "O(n)"],
    ["BFS", "O(V + E)", "O(V)"],
    ["Dijkstra (binary heap)", "O((V + E) log V)", "O(V + E)"],
    ["A* (Manhattan)", "O((V + E) log V) worst case", "O(V + E)"],
    ["Nearest Neighbor", "O(k² · S)", "O(V)"],
    ["2-opt, one full pass", "O(k⁴)", "O(k²)"],
    ["Greedy insertion", "O(k · (R + k) · S)", "O(k²)"],
    ["Space-time A*, one robot", "O(VT log(VT))", "O(VT)"],
  ];
  g(1);
  s.addTable([[th("Operation"), th("Time"), th("Space")], ...cx.map((r, i) => [
    { text: r[0], options: { bold: true, color: C.text2 } },
    { text: r[1], options: { fontFace: "Cambria Math" } },
    { text: r[2], options: { fontFace: "Cambria Math" } },
  ])], { x: 0.6, y: 1.85, w: 12.1, colW: [5.0, 4.4, 2.7], rowH: 0.42, ...tableOpts, ...nm() });

  // ================= 15. Results 1 =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "Results: shortest-path search", "Seeded warehouses from 10×10 to 80×80, mean of 3 runs. All three always found the same distance", "Results");
  const cats = ["10×10", "20×20", "40×40", "80×80"];
  g(1);
  chart(s, pres.charts.BAR, [
    { name: "BFS", labels: cats, values: [95, 361, 1410, 5760] },
    { name: "Dijkstra", labels: cats, values: [95, 361, 1410, 5760] },
    { name: "A*", labels: cats, values: [70, 148, 524, 2928] },
  ], { ...chartFrame, x: 0.6, y: 1.8, w: 6.0, h: 4.3, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60, chartColors: [ALGO.bfs, ALGO.dijkstra, ALGO.astar], title: "Cells explored", dataLabelPosition: "outEnd", valAxisLabelFormatCode: "#,##0", dataLabelFormatCode: "#,##0" });
  g(2);
  chart(s, pres.charts.LINE, [
    { name: "BFS", labels: cats, values: [0.14, 0.53, 2.11, 9.06] },
    { name: "Dijkstra", labels: cats, values: [0.19, 0.71, 2.96, 13.25] },
    { name: "A*", labels: cats, values: [0.18, 0.41, 1.46, 8.91] },
  ], { ...chartFrame, x: 6.75, y: 1.8, w: 5.95, h: 4.3, chartColors: [ALGO.bfs, ALGO.dijkstra, ALGO.astar], title: "Time per search (ms)", lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 7, showValue: false, valAxisLabelFormatCode: "0" });
  g(3);
  T(s, "At 80×80, A* explored about half as many cells. Dijkstra was slowest here because every move costs the same, so the heap only adds work. Times depend on the machine.", { x: 0.6, y: 6.25, w: 12.1, h: 0.6, fontSize: 13 });

  // ================= 16. Results 2 =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "Results: pickup order and fleet size", "Left: one robot on the benchmark warehouses. Right: the 20×20 demo layout with 3 pickups", "Results");
  g(1);
  chart(s, pres.charts.BAR, [
    { name: "Nearest Neighbor", labels: ["20×20", "40×40", "80×80"], values: [62, 190, 500] },
    { name: "NN + 2-opt", labels: ["20×20", "40×40", "80×80"], values: [62, 160, 384] },
  ], { ...chartFrame, x: 0.6, y: 1.8, w: 6.0, h: 4.3, barDir: "col", barGrouping: "clustered", barGapWidthPct: 70, chartColors: ["9AA3B0", HEX.accent1], title: "Tour length (steps)", dataLabelPosition: "outEnd" });
  g(2);
  chart(s, pres.charts.BAR, [
    { name: "Job finished (tick)", labels: ["1 robot", "2 robots", "3 robots"], values: [68, 34, 34] },
    { name: "Total steps walked", labels: ["1 robot", "2 robots", "3 robots"], values: [68, 42, 42] },
  ], { ...chartFrame, x: 6.75, y: 1.8, w: 5.95, h: 4.3, barDir: "col", barGrouping: "clustered", barGapWidthPct: 70, chartColors: [HEX.dk2, "7DB7EA"], title: "Number of robots", dataLabelPosition: "outEnd" });
  g(3);
  T(s, "2-opt shortened the 40×40 tour by 16% and the 80×80 tour by 23%. Two robots finished in half the time; a third robot did not help on this small layout.", { x: 0.6, y: 6.25, w: 12.1, h: 0.6, fontSize: 13 });

  // ================= 17. Testing & demo =================
  s = pres.addSlide({ masterName: "Content", sectionTitle: "System and results" });
  head(s, "Testing and live demo", "88 automated unit tests, plus four cases shown live", "Testing and demo");
  g(1);
  T(s, "What the tests check", { x: 0.6, y: 1.85, w: 5.3, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  T(s, [
    { text: "Queue, MinHeap and HashMap behaviour", options: { bullet: true, breakLine: true } },
    { text: "BFS, Dijkstra and A* return equal distances", options: { bullet: true, breakLine: true } },
    { text: "Tours visit every pickup exactly once", options: { bullet: true, breakLine: true } },
    { text: "Fleet plans have no shared cells or swaps", options: { bullet: true, breakLine: true } },
    { text: "Web API: replanning, errors, saved layouts", options: { bullet: true, breakLine: true } },
    { text: "AI layer: model discovery, action checks, attachments", options: { bullet: true } },
  ], { x: 0.6, y: 2.3, w: 5.3, h: 2.6, fontSize: 13, paraSpaceAfter: 6 });
  g(2);
  T(s, "Live demo", { x: 0.6, y: 4.95, w: 5.3, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  T(s, [
    { text: "Normal run: one robot, A*, three pickups", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "BFS vs Dijkstra vs A* side by side", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "Three robots with 2-opt", options: { bullet: { type: "number" }, breakLine: true } },
    { text: "Edge case: block a path mid-run; wall in a pickup", options: { bullet: { type: "number" } } },
  ], { x: 0.6, y: 5.35, w: 5.3, h: 1.5, fontSize: 13, paraSpaceAfter: 3 });
  g(3);
  const fh = await img(s, path.join(IMG, "follow3d.png"), 6.75, 1.85, 5.95);
  T(s, "Follow camera tracking robot R2 in the 3D view", { x: 6.75, y: 1.9 + fh, w: 5.95, h: 0.3, fontSize: 11, color: MUTED });

  // ================= 18. Conclusion =================
  pres.addSection({ title: "Conclusion" });
  s = pres.addSlide({ masterName: "Closing", sectionTitle: "Conclusion" });
  s.addText("Conclusion", { placeholder: "title" });
  s.addText("Each algorithm answers one part of the problem", { placeholder: "lead" });
  const concl = [
    ["Shortest paths", "BFS is enough on a grid with equal move costs. A* gives the same distance with less search. Dijkstra is the general case for weighted moves."],
    ["Pickup order", "Nearest Neighbor gives a quick first order; 2-opt shortens long tours at the cost of extra planning time."],
    ["Fleet", "Greedy insertion splits the work; space-time A* keeps robots apart. The result is good, but not guaranteed optimal."],
  ];
  concl.forEach(([t, d2], i) => {
    g(1 + i);
    const x = 0.6 + i * 4.1;
    if (i) R(s, pres.shapes.LINE, { x: x - 0.2, y: 2.15, w: 0, h: 2.6, line: { color: "3A5A8C", width: 0.75 } });
    T(s, t, { x, y: 2.1, w: 3.75, h: 0.4, fontSize: 18, bold: true, color: "FFFFFF" });
    T(s, d2, { x, y: 2.6, w: 3.75, h: 2.1, fontSize: 13.5, color: "D0DBEC" });
  });
  g(4);
  T(s, [
    { text: "Future work  ", options: { bold: true, color: "FFA94D" } },
    { text: "compare with an exact solver on small cases; test more robots and denser pickups.", options: { color: "FFFFFF" } },
  ], { x: 0.6, y: 5.1, w: 12.1, h: 0.4, fontSize: 14 });
  g(5);
  T(s, "Thank you. Questions?", { x: 0.6, y: 6.0, w: 12.1, h: 0.7, fontSize: 30, bold: true, color: "FFFFFF", fontFace: "Segoe UI Semibold" });

  allSlides.forEach((sl, i) => {
    const e = SCRIPT.slides[i];
    sl.addNotes(`Speaker ${e.speaker}: ${e.title}` + "\n\n" + e.text.join("\n\n"));
  });
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
