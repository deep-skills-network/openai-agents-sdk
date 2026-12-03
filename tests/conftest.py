from __future__ import annotations

import pytest

from research_assistant.config import ModelProvider, SearchBackend, Settings
from research_assistant.service import ResearchService


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        model_provider=ModelProvider.SCRIPTED,
        search_backend=SearchBackend.FIXTURE,
        data_dir=str(tmp_path / "data"),
        delivery_dir=str(tmp_path / "outbox"),
        tracing_enabled=False,
        _env_file=None,  # type: ignore[call-arg]
    )


@pytest.fixture
def service(settings: Settings) -> ResearchService:
    return ResearchService(settings)


COMPARATIVE_QUERY = "Compare open-source agent frameworks for enterprise use"
