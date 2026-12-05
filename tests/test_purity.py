import os
import subprocess
import sys

from tools.check_core_purity import check_dir, check_source

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_core_has_no_violations():
    assert check_dir(os.path.join(ROOT, "routewise", "core")) == []


def test_checker_script_exit_code():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_core_purity.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_checker_catches_violations():
    bad = "import heapq\nx = {}\ny = sorted([1])\nz = max([1, 2])\nw = min(1, 2)\nl.sort()\ns = {1}\n"
    v = check_source(bad, "bad.py")
    assert len(v) == 6  # min(1, 2) with two scalars is allowed
