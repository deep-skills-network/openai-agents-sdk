"""Vercel entrypoint: Vercel looks for a FastAPI instance named `app` in ./app.py.

Locally, prefer `uv run research-assistant serve`.
"""

import sys
from pathlib import Path

try:
    from research_assistant.api import app
except ModuleNotFoundError:  # project not installed as a package (src layout)
    sys.path.insert(0, str(Path(__file__).parent / "src"))
    from research_assistant.api import app

__all__ = ["app"]
