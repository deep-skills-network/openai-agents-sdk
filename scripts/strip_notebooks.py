"""Strip outputs and execution counts from notebooks before commit (keeps diffs reviewable)."""

from __future__ import annotations

import sys

import nbformat


def strip(path: str) -> bool:
    nb = nbformat.read(path, as_version=4)
    changed = False
    for cell in nb.cells:
        if cell.cell_type == "code" and (cell.outputs or cell.execution_count):
            cell.outputs, cell.execution_count = [], None
            changed = True
    if changed:
        nbformat.write(nb, path)
    return changed


if __name__ == "__main__":
    changed = [p for p in sys.argv[1:] if strip(p)]
    for p in changed:
        print(f"stripped {p}")
    raise SystemExit(1 if changed else 0)
