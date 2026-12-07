# RouteWise – presentation files

| File | What it is |
|---|---|
| `RouteWise_Presentation.pptx` / `.pdf` | The 18-slide presentation (with animations and speaker notes) |
| `RouteWise_Preparation_Guide.docx` / `.pdf` | Full preparation guide: system, data structures, every algorithm with examples and figures, complexity, results, demo plan, tests, likely questions |
| `RouteWise_Speaker_Scripts.docx` / `.pdf` | The script for each of the five speakers |
| `images/screenshots/` | Screenshots of the app used in the slides and the guide |
| `images/figures/` | Algorithm illustrations (BFS rings, A* f = g + h, 2-opt, greedy insertion, space-time A*, …) |
| `build/` | Scripts that produced the files above |

## Speakers

| Speaker | Slides | Topic |
|---|---|---|
| 1 | 1–4 | Introduction, the problem |
| 2 | 5–7 | System design, BFS, Dijkstra, A* |
| 3 | 8–10 | Nearest Neighbor, 2-opt, greedy insertion |
| 4 | 11–13 | Space-time A*, how the parts work together, AI assistant |
| 5 | 14–18 | Complexity, results, testing and demo, conclusion |

The team table on slide 2 is left empty to fill in.

## Rebuilding (optional)

Needs Node.js (`npm install pptxgenjs docx sharp puppeteer-core`), Python with
matplotlib, and the app running at `http://127.0.0.1:5000` for the screenshots.
`build2.js` builds the slides, `animate.ps1` adds the animations in PowerPoint,
`build_docs.js` builds the two Word files, `illustrations.py` draws the figures.
