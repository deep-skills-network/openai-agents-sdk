"""Execute every module notebook top to bottom in offline scripted mode.

Used by CI so labs can never silently rot. Notebooks must run with no API keys.

    uv run python scripts/run_notebooks.py [path ...]
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def run(path: Path) -> float:
    nb = nbformat.read(path, as_version=4)
    start = time.monotonic()
    NotebookClient(
        nb, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(path.parent)}}
    ).execute()
    return time.monotonic() - start


def main(argv: list[str]) -> int:
    os.environ.update(
        {
            "RA_MODEL_PROVIDER": "scripted",
            "RA_SEARCH_BACKEND": "fixture",
            "RA_TRACING_ENABLED": "false",
            "RA_LOG_LEVEL": "WARNING",
            "RA_DATA_DIR": str(ROOT / ".data" / "notebooks"),
            "RA_DELIVERY_DIR": str(ROOT / ".data" / "notebooks" / "outbox"),
        }
    )
    paths = [Path(p).resolve() for p in argv] or sorted((ROOT / "modules").glob("*/lab.ipynb"))
    failed = []
    for p in paths:
        try:
            print(f"ok   {p.relative_to(ROOT)} ({run(p):.1f}s)")
        except Exception as exc:  # report every failure, not just the first
            failed.append(p)
            print(f"FAIL {p.relative_to(ROOT)}: {type(exc).__name__}: {str(exc)[:500]}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
