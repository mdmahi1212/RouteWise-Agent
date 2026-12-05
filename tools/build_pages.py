"""Build the static GitHub Pages site into _site/.

The page is the same frontend as the local app, with window.ROUTEWISE_STATIC = true:
api.js then runs the unchanged `routewise` Python package inside the browser (Pyodide)
instead of calling the Flask server over HTTP.

python tools/build_pages.py [out_dir]
"""
from __future__ import annotations

import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_site"))
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    # page
    with open(os.path.join(ROOT, "web", "templates", "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    marker = '<script type="module" src="static/js/main.js"></script>'
    if marker not in html:
        raise SystemExit("index.html: main.js script tag not found")
    html = html.replace(marker, "<script>window.ROUTEWISE_STATIC = true;</script>\n" + marker)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(html)
    # static assets + benchmark images
    shutil.copytree(os.path.join(ROOT, "web", "static"), os.path.join(out, "static"))
    res = os.path.join(ROOT, "bench", "results")
    os.makedirs(os.path.join(out, "bench", "results"))
    for name in os.listdir(res):
        if name.endswith(".png"):
            shutil.copy(os.path.join(res, name), os.path.join(out, "bench", "results", name))
    # python package (+ benchmark CSV/summary so /api/bench/results works in the browser)
    os.makedirs(os.path.join(out, "py"))
    with zipfile.ZipFile(os.path.join(out, "py", "routewise.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for base, _dirs, files in os.walk(os.path.join(ROOT, "routewise")):
            for f in files:
                if f.endswith(".py"):
                    full = os.path.join(base, f)
                    z.write(full, os.path.relpath(full, ROOT).replace(os.sep, "/"))
        for name in os.listdir(res):
            if name.endswith((".csv", ".md", ".png")):
                z.write(os.path.join(res, name), f"bench/results/{name}")
    open(os.path.join(out, ".nojekyll"), "w").close()
    print(f"built static site in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
