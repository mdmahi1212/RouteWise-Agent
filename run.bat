@echo off
REM RouteWise-Agent launcher (Windows): creates .venv if missing, installs deps once, starts the server, opens the browser.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
.venv\Scripts\python.exe -c "import flask, matplotlib" 2>nul
if errorlevel 1 (
  echo Installing dependencies...
  if exist wheels (
    .venv\Scripts\python.exe -m pip install --no-index --find-links wheels -r requirements.txt
  ) else (
    .venv\Scripts\python.exe -m pip install -r requirements.txt
  )
)
.venv\Scripts\python.exe run_server.py --port 5000
