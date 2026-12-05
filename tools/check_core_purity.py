"""Static purity checker for routewise/core/.

Parses every .py file in routewise/core with the `ast` module and fails
(exit code 1) if any forbidden built-in shortcut is used. This enforces the
course rule: core algorithms and data structures must be implemented from
scratch.

Usage:  python tools/check_core_purity.py [core_dir]
"""
from __future__ import annotations

import ast
import os
import sys

FORBIDDEN_CALLS = {"dict", "set", "frozenset", "sorted"}
FORBIDDEN_MODULES = {
    "heapq", "collections", "bisect", "queue", "itertools", "functools",
    "networkx", "scipy", "numpy",
}
SINGLE_ARG_FORBIDDEN = {"min", "max"}


def check_source(source: str, filename: str) -> list[str]:
    """Return a list of 'file:line: message' violations for one source text."""
    tree = ast.parse(source, filename=filename)
    out: list[str] = []

    def bad(node: ast.AST, msg: str) -> None:
        out.append(f"{filename}:{getattr(node, 'lineno', 0)}: {msg}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            bad(node, "dict literal {} is forbidden in core")
        elif isinstance(node, ast.Set):
            bad(node, "set literal is forbidden in core")
        elif isinstance(node, ast.DictComp):
            bad(node, "dict comprehension is forbidden in core")
        elif isinstance(node, ast.SetComp):
            bad(node, "set comprehension is forbidden in core")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name):
                if fn.id in FORBIDDEN_CALLS:
                    bad(node, f"call to built-in '{fn.id}()' is forbidden in core")
                elif fn.id in SINGLE_ARG_FORBIDDEN and len(node.args) == 1:
                    bad(node, f"'{fn.id}()' over a collection is forbidden (two scalars only)")
            elif isinstance(fn, ast.Attribute) and fn.attr == "sort":
                bad(node, "'.sort()' is forbidden in core (use merge_sort)")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_MODULES:
                    bad(node, f"import of '{alias.name}' is forbidden in core")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod in FORBIDDEN_MODULES:
                bad(node, f"import from '{node.module}' is forbidden in core")
    return out


def check_dir(core_dir: str) -> list[str]:
    """Check every .py file under core_dir; return all violations."""
    violations: list[str] = []
    for root, _dirs, files in os.walk(core_dir):
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(root, name)
                with open(path, encoding="utf-8") as fh:
                    violations.extend(check_source(fh.read(), path))
    return violations


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    core = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "routewise", "core")
    core = os.path.normpath(core)
    violations = check_dir(core)
    for v in violations:
        print(v)
    if violations:
        print(f"PURITY CHECK FAILED: {len(violations)} violation(s)")
        return 1
    print(f"Purity check passed: 0 violations in {core}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
