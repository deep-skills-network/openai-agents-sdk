"""Choose the model behind every agent from configuration.

Agents ask the factory for a model by *role* ("planner", "writer", ...).
That single seam lets the same code run against:

- a live model (OpenAI, or a local open-weight model via Ollama),
- a cassette replaying recorded live runs (deterministic, realistic), or
- a scripted test double (deterministic, used for tests and fault injection).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from agents import Model, OpenAIChatCompletionsModel, OpenAIResponsesModel
from openai import AsyncOpenAI

from research_assistant.config import ModelProvider, Settings
from research_assistant.llm.cassette import Cassette, RecordingModel, ReplayingModel
from research_assistant.llm.scripted import ScriptedModel

ROLES = (
    "router",
    "planner",
    "researcher",
    "writer",
    "evaluator",
    "assistant",
    "manager",
    "judge",
    "triage",  # course demos: handoffs (M03)
    "specialist",
)


def open_cassette(settings: Settings, label: str) -> Cassette | None:
    if settings.model_provider is ModelProvider.REPLAY and settings.cassette:
        return Cassette.open(settings.cassette, "replay")
    if settings.cassette_record and settings.cassette:
        return Cassette.open(settings.cassette, "record", label=label)
    return None


@dataclass
class ModelFactory:
    settings: Settings
    faults: str | None = None
    _client: AsyncOpenAI | None = field(default=None, init=False, repr=False)
    cassette: Cassette | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.cassette = open_cassette(self.settings, self._live_label())

    def _live_label(self) -> str:
        s = self.settings
        if s.model_provider is ModelProvider.SCRIPTED:
            return "scripted"
        if s.model_provider is ModelProvider.OLLAMA:
            return f"ollama:{s.ollama_model}"
        return s.openai_model

    @property
    def label(self) -> str:
        """Model identifier used for pricing and telemetry."""
        if self.settings.model_provider is ModelProvider.REPLAY and self.cassette:
            return f"replay:{self.cassette.meta.get('model', 'unknown')}"
        return self._live_label()

    def _openai_client(self) -> AsyncOpenAI:
        if self._client is None:
            s = self.settings
            if s.model_provider is ModelProvider.OLLAMA:
                self._client = AsyncOpenAI(
                    base_url=s.ollama_base_url, api_key="ollama", timeout=s.model_timeout_s
                )
            else:
                key = s.openai_api_key.get_secret_value() if s.openai_api_key else None
                self._client = AsyncOpenAI(api_key=key, timeout=s.model_timeout_s, max_retries=2)
        return self._client

    def _base(self, role: str) -> Model:
        s = self.settings
        if s.model_provider is ModelProvider.REPLAY:
            assert self.cassette is not None
            return ReplayingModel(role, self.cassette)
        if s.model_provider is ModelProvider.SCRIPTED:
            return ScriptedModel(role=role, faults=self.faults)
        if s.model_provider is ModelProvider.OLLAMA:
            # Local models speak Chat Completions; tool calling and JSON quality vary by model.
            return OpenAIChatCompletionsModel(
                model=s.ollama_model, openai_client=self._openai_client()
            )
        model = (s.judge_model or s.openai_model) if role == "judge" else s.openai_model
        return OpenAIResponsesModel(model=model, openai_client=self._openai_client())

    def for_role(self, role: str) -> Model:
        if role not in ROLES:
            raise ValueError(f"unknown role {role!r}")
        model = self._base(role)
        if self.settings.cassette_record and self.cassette is not None:
            return RecordingModel(model, role, self.cassette)
        return model
