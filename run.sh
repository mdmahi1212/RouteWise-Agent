#!/usr/bin/env sh
# RouteWise-Agent launcher (macOS/Linux): creates .venv if missing, installs deps once, starts the server, opens the browser.
cd "$(dirname "$0")" || exit 1
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
if [ ! -x .venv/bin/python ]; then
  echo "Creating virtual environment..."
  $PY -m venv .venv || exit 1
fi
if ! .venv/bin/python -c "import flask, matplotlib" 2>/dev/null; then
  echo "Installing dependencies..."
  if [ -d wheels ]; then
    .venv/bin/python -m pip install --no-index --find-links wheels -r requirements.txt
  else
    .venv/bin/python -m pip install -r requirements.txt
  fi
fi
exec .venv/bin/python run_server.py --port 5000
