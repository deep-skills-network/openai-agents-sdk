"""Record live runs once, replay them deterministically forever ("cassettes").

The VCR pattern applied to agents. In record mode, every model call and every
search call is executed for real and its response stored under a key derived
from the request. In replay mode, the same requests are answered from the
cassette with no network access, and an unknown request fails loudly
(`CassetteMissError`) instead of silently calling a paid API.

Determinism: request content must be identical between recording and replay.
Recording and replay therefore run research and tool calls sequentially
(`Settings.effective_concurrency`), and volatile fields (item ids, encrypted
reasoning, status) are dropped from keys.

A model key covers everything the model is shown or told: instructions, the
conversation, each tool's name, description and parameter schema, handoffs,
the output JSON schema and the behavioural model settings. Editing a tool
docstring, adding a parameter, changing an output field or a temperature
therefore makes replay fail loudly, which is the point: re-record after any
behaviour change.

What keys cannot cover is the outside world. Recorded search results are a
snapshot; a provider that changes its response shape or content is caught by
strict response contracts (`tools/sources.py`) and the scheduled drift check
(`evals/drift.py`), not by replay.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from agents import Model, ModelResponse, ModelSettings, Usage
from openai.types.responses import ResponseOutputItem
from openai.types.responses.response_usage import InputTokensDetails, OutputTokensDetails
from pydantic import BaseModel, TypeAdapter

from research_assistant import __version__
from research_assistant.prompts import PROMPT_VERSION
from research_assistant.schemas import SourceKind
from research_assistant.tools.evidence import RawHit
from research_assistant.tools.http import ToolError

FORMAT_VERSION = 2  # v2: keys include tool schemas, output schema and model settings
VOLATILE_KEYS = {"id", "status", "encrypted_content", "created_at", "response_id"}
# Model settings that change transport or bookkeeping, not what the model does.
NON_BEHAVIOURAL_SETTINGS = {
    "metadata",
    "extra_headers",
    "extra_query",
    "timeout",
    "retry",
    "store",
    "include_usage",
    "preserve_raw_usage",
}
_OUTPUT_ITEM: TypeAdapter[Any] = TypeAdapter(ResponseOutputItem)


class CassetteMissError(RuntimeError):
    """A request that was never recorded. Re-record the cassette."""


# ------------------------------------------------------------------ keys


def _plain(obj: Any) -> Any:
    if isinstance(obj, BaseModel):
        return _plain(obj.model_dump(mode="json"))
    if isinstance(obj, dict):
        # Drop volatile ids and explicit nulls: "unset" and "null" must hash the same.
        return {
            k: _plain(v) for k, v in sorted(obj.items()) if k not in VOLATILE_KEYS and v is not None
        }
    if isinstance(obj, list | tuple):
        return [_plain(v) for v in obj]
    return obj


def _tool_contract(tool: Any) -> dict[str, Any]:
    """What the model sees of a tool: its name, description and parameter schema."""
    return {
        "name": getattr(tool, "name", str(tool)),
        "description": getattr(tool, "description", None),
        "parameters": _plain(getattr(tool, "params_json_schema", None)),
        "strict": getattr(tool, "strict_json_schema", None),
    }


def _output_contract(output_schema: Any) -> Any:
    if output_schema is None:
        return None
    name = getattr(output_schema, "name", None)
    schema = getattr(output_schema, "json_schema", None)
    return {
        "name": name() if callable(name) else str(name),
        "schema": _plain(schema()) if callable(schema) else None,
    }


def _settings_contract(model_settings: ModelSettings | None) -> dict[str, Any]:
    if model_settings is None:
        return {}
    data = model_settings.to_json_dict()
    return _plain({k: v for k, v in data.items() if k not in NON_BEHAVIOURAL_SETTINGS})


def model_key(
    role: str,
    system: str | None,
    input: Any,
    tools: list[Any],
    output_schema: Any,
    model_settings: ModelSettings | None = None,
    handoffs: list[Any] | None = None,
) -> str:
    payload = {
        "system": system or "",
        "input": _plain(input),
        "tools": sorted(
            (_tool_contract(t) for t in tools), key=lambda c: json.dumps(c, sort_keys=True)
        ),
        "handoffs": sorted(
            getattr(h, "tool_name", None) or getattr(h, "name", str(h)) for h in handoffs or []
        ),
        "output": _output_contract(output_schema),
        "settings": _settings_contract(model_settings),
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:20]
    return f"{role}:{digest}"


def search_key(source: SourceKind, query: str, limit: int) -> str:
    return f"{source.value}:{limit}:{' '.join(query.lower().split())}"


def _dump(obj: Any) -> dict[str, Any] | None:
    return obj.model_dump(mode="json") if isinstance(obj, BaseModel) else None


# ------------------------------------------------------------- the store


@dataclass
class Cassette:
    path: Path
    mode: Literal["record", "replay"]
    meta: dict[str, Any] = field(default_factory=dict)
    model: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    search: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    _cursor: dict[str, int] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @classmethod
    def open(cls, path: str, mode: Literal["record", "replay"], label: str = "") -> Cassette:
        """One shared instance per path and mode in a process (evals run many services)."""
        key = (str(Path(path).resolve()), mode)
        if key in _REGISTRY:
            return _REGISTRY[key]
        p = Path(path)
        if mode == "replay":
            if not p.exists():
                raise FileNotFoundError(f"cassette not found: {p}")
            data = json.loads(p.read_text(encoding="utf-8"))
            if data.get("format") != FORMAT_VERSION:
                raise ValueError(
                    f"cassette {p} has format {data.get('format')}, expected {FORMAT_VERSION}: "
                    "re-record it with `evals.run --record`"
                )
            cassette = cls(p, mode, data["meta"], data["model"], data["search"])
        else:
            cassette = cls(
                p,
                mode,
                meta={
                    "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "model": label,
                    "prompt_version": PROMPT_VERSION,
                    "app_version": __version__,
                },
            )
        _REGISTRY[key] = cassette
        return cassette

    # ------------------------------------------------------------- model
    def record_model(self, key: str, response: ModelResponse) -> None:
        u = response.usage
        entry = {
            "output": [item.model_dump(mode="json") for item in response.output],
            "usage": {
                "requests": u.requests,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "total_tokens": u.total_tokens,
                "input_tokens_details": _dump(getattr(u, "input_tokens_details", None)),
                "output_tokens_details": _dump(getattr(u, "output_tokens_details", None)),
            },
        }
        with self._lock:
            self.model.setdefault(key, []).append(entry)

    def replay_model(self, key: str) -> ModelResponse:
        entry = self._next(self.model, key)
        u = entry["usage"]
        usage = Usage(
            requests=u["requests"],
            input_tokens=u["input_tokens"],
            output_tokens=u["output_tokens"],
            total_tokens=u["total_tokens"],
        )
        # model_construct: tolerate fields added or removed by later openai SDK versions.
        if u.get("input_tokens_details"):
            usage.input_tokens_details = InputTokensDetails.model_construct(
                **u["input_tokens_details"]
            )
        if u.get("output_tokens_details"):
            usage.output_tokens_details = OutputTokensDetails.model_construct(
                **u["output_tokens_details"]
            )
        output = [_OUTPUT_ITEM.validate_python(item) for item in entry["output"]]
        return ModelResponse(output=output, usage=usage, response_id=None)

    # ------------------------------------------------------------ search
    def record_search(self, key: str, hits: list[RawHit] | None, error: ToolError | None) -> None:
        entry: dict[str, Any] = (
            {
                "error": str(error),
                "source": error.source,
                "retryable": error.retryable,
                "kind": error.kind,
            }
            if error
            else {"hits": [dict(h.__dict__) for h in hits or []]}
        )
        with self._lock:
            self.search.setdefault(key, []).append(entry)

    def replay_search(self, key: str) -> list[RawHit]:
        entry = self._next(self.search, key)
        if "error" in entry:
            raise ToolError(
                entry["source"],
                entry["error"].split(": ", 1)[-1],
                retryable=entry["retryable"],
                kind=entry.get("kind", "error"),
            )
        return [RawHit(**h) for h in entry["hits"]]

    # ----------------------------------------------------------- helpers
    def _next(self, table: dict[str, list[dict[str, Any]]], key: str) -> dict[str, Any]:
        with self._lock:
            entries = table.get(key)
            if not entries:
                raise CassetteMissError(
                    f"No recording for request {key!r} in {self.path.name} "
                    f"(recorded with prompts {self.meta.get('prompt_version')}, "
                    f"now {PROMPT_VERSION}). "
                    "Prompts, tool or output schemas, model settings or inputs changed: "
                    "re-record the cassette."
                )
            i = self._cursor.get(key, 0)
            self._cursor[key] = i + 1
            return entries[i % len(entries)]  # identical requests reuse recordings in order

    def save(self) -> None:
        with self._lock:
            data = {
                "format": FORMAT_VERSION,
                "meta": self.meta,
                "model": self.model,
                "search": self.search,
            }
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)


_REGISTRY: dict[tuple[str, str], Cassette] = {}


def reset_registry() -> None:
    """Forget open cassettes (tests)."""
    _REGISTRY.clear()


# --------------------------------------------------------------- wrappers


class RecordingModel(Model):
    def __init__(self, inner: Model, role: str, cassette: Cassette) -> None:
        self.inner, self.role, self.cassette = inner, role, cassette

    async def get_response(
        self,
        system_instructions,
        input,
        model_settings,
        tools,
        output_schema,  # type: ignore[no-untyped-def]
        handoffs,
        tracing,
        **kwargs,
    ):
        response = await self.inner.get_response(
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            **kwargs,
        )
        key = model_key(
            self.role, system_instructions, input, tools, output_schema, model_settings, handoffs
        )
        self.cassette.record_model(key, response)
        return response

    def stream_response(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("Cassettes record Runner.run, not streamed token output.")


class ReplayingModel(Model):
    def __init__(self, role: str, cassette: Cassette) -> None:
        self.role, self.cassette = role, cassette

    async def get_response(
        self,
        system_instructions,
        input,
        model_settings,
        tools,
        output_schema,  # type: ignore[no-untyped-def]
        handoffs,
        tracing,
        **kwargs,
    ):
        key = model_key(
            self.role, system_instructions, input, tools, output_schema, model_settings, handoffs
        )
        return self.cassette.replay_model(key)

    def stream_response(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("Cassettes replay Runner.run, not streamed token output.")


@dataclass
class RecordingProvider:
    inner: Any
    source: SourceKind
    cassette: Cassette
    name: str = "recording"

    async def search(self, query: str, limit: int) -> list[RawHit]:
        key = search_key(self.source, query, limit)
        try:
            hits = await self.inner.search(query, limit)
        except ToolError as exc:
            self.cassette.record_search(key, None, exc)
            raise
        self.cassette.record_search(key, hits, None)
        return hits


@dataclass
class ReplayingProvider:
    source: SourceKind
    cassette: Cassette
    name: str = "replay"

    async def search(self, query: str, limit: int) -> list[RawHit]:
        return self.cassette.replay_search(search_key(self.source, query, limit))
