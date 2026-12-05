"""Start the RouteWise-Agent server from any working directory (used by run scripts and IDE launchers)."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from routewise.api.server import main  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv += ["--no-browser", "--port", "5050"]
    main()
