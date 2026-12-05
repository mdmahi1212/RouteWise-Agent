# RouteWise Agent

RouteWise Agent is a Streamlit-based warehouse route optimization project for the Design and Analysis of Algorithms course.

## Implemented Sections

- Configurable warehouse grid, indexed graph, and coordinate validation
- Custom queue and binary min-heap
- BFS, Dijkstra, A*, Nearest Neighbor, and 2-opt algorithm modules
- Simulation controller for robot movement, item collection, and replanning
- SQLite storage for warehouse configurations and benchmark records
- Repeatable seeded benchmarks comparing BFS, Dijkstra, A*, Nearest Neighbor,
  and 2-opt, with runtime, route distance, explored-node counts, and history charts
- Streamlit dashboard with 2D/3D warehouse views, 3D robot and shelf models,
  one-click animated route playback, grouped controls, obstacle updates, saved
  layouts, and analytics
- Local Ollama vision assistant for simulation explanations, image analysis,
  and confirmed route/obstacle actions; optional OpenAI provider
- Unit tests for core algorithms, simulation, and persistence

## Project Structure

```text
RouteWise-Agent/
├── app.py
├── README.md
├── requirements.txt
├── src/
│   ├── warehouse/
│   │   ├── grid.py
│   │   └── graph.py
│   ├── data_structures/
│   ├── algorithms/
│   ├── services/
│   │   └── simulation_controller.py
│   ├── ai/
│   │   └── assistant.py
│   ├── visualization/
│   │   ├── warehouse_view.py
│   │   └── warehouse_3d_view.py
│   ├── storage/
│   │   └── sqlite_repository.py
│   ├── benchmark/
│   │   └── benchmark_runner.py
├── ui/
│   ├── dashboard.py
│   └── styles.py
├── tests/
├── data/
├── config/
└── presentation/
```

SQLite is used for saved warehouse configurations and benchmark history. By
default the database is created at `data/routewise.db` when the repository is
first instantiated. The database file is excluded from version control.

## Setup

```powershell
cd "C:\Users\Nahid Hasan\Algorithm Project\RouteWise-Agent"
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m unittest discover -s tests -v
```

The assistant uses a local Ollama model by default, so it does not require an
API key. Install [Ollama for Windows](https://ollama.com/download/windows),
then download the default vision model:

```powershell
ollama pull qwen2.5vl:3b
py -m streamlit run app.py
```

Ollama runs the model on your computer. The 3B model download is about 3.2 GB;
response speed depends on your hardware. Chat accepts up to three PNG, JPEG, or
WEBP images of 5 MB each. Uploaded images are sent to the configured provider:
they stay local with the default Ollama setup.

To use OpenAI instead, set `ROUTEWISE_AI_PROVIDER` and `OPENAI_API_KEY` in the
PowerShell session before launching the dashboard:

```powershell
$env:ROUTEWISE_AI_PROVIDER = "openai"
$env:OPENAI_API_KEY = "your-api-key"
$env:ROUTEWISE_OPENAI_MODEL = "gpt-4o-mini"
py -m streamlit run app.py
```

The key is not stored in the repository or database. Route calculations and
warehouse changes are handled by the local algorithm/controller modules, and
AI-proposed actions require explicit confirmation.

## Benchmarking

Open **Run algorithm benchmarks** in the dashboard to select a seeded scenario
and run 1–10 repetitions. Presets cover 10 x 10, 20 x 20, 40 x 40, and 80 x 80
grids, plus a higher-obstacle dynamic scenario. The runner verifies that BFS,
Dijkstra, and A* agree on shortest-path distance and that 2-opt does not
increase the Nearest Neighbor route distance. Timing excludes visualization,
database writes, and AI requests. Summary measurements are stored in SQLite
with scenario and repetition metadata and displayed in the analytics section.

Team member names and contributions are placeholders until the team list is
finalized.

