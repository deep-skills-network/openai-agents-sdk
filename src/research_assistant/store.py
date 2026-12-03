"""Run records in SQLite.

Good enough for a single process and for learning. On serverless platforms
the filesystem is ephemeral (Vercel: only /tmp is writable and it does not
persist), so records there are best-effort; module 6 discusses moving this to
a managed database behind the same interface.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import ResearchOutcome

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    user_id TEXT NOT NULL,
    query TEXT NOT NULL,
    workflow TEXT NOT NULL,
    status TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    report_md TEXT NOT NULL
)
"""


class RunStore:
    def __init__(self, data_dir: str) -> None:
        self.path = Path(data_dir) / "runs.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute(SCHEMA)

    def _save(self, query: str, user_id: str, outcome: ResearchOutcome) -> None:
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    outcome.metrics.run_id,
                    datetime.now(UTC).isoformat(),
                    user_id,
                    query,
                    outcome.metrics.workflow,
                    outcome.status,
                    PROMPT_VERSION,
                    outcome.metrics.model_dump_json(),
                    outcome.markdown,
                ),
            )

    async def save(self, query: str, user_id: str, outcome: ResearchOutcome) -> None:
        await asyncio.to_thread(self._save, query, user_id, outcome)

    def get(self, run_id: str, user_id: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM runs WHERE run_id = ? AND user_id = ?", (run_id, user_id)
            ).fetchone()
        if row is None:
            return None
        record = dict(row)
        record["metrics"] = json.loads(record.pop("metrics_json"))
        return record
