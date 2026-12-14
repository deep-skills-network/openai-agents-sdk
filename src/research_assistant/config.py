"""Centralised, typed configuration.

Every knob that changes behaviour, cost or risk lives here, is read from the
environment (or `.env`), and is validated at start-up. Nothing else in the
code base reads `os.environ` directly.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Vercel Hobby max function duration is 300 s (verified 2026-12-03). Keep a margin
# for start-up, persistence and streaming the final result.
VERCEL_SAFE_TIMEOUT_S = 270.0


def find_env_file(start: Path | None = None) -> Path | None:
    """The nearest `.env`, searching from `start` (default: the working directory) upwards.

    A notebook's working directory is its own folder (`modules/m01-first-agent/`), in
    VS Code and JupyterLab alike, so a plain relative `.env` would silently miss the one at
    the repo root and every lab would fall back to scripted mode. The search stops at the
    project root (the first folder with a `pyproject.toml`), so a `.env` belonging to some
    other project higher up is never picked up.
    """
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / ".env").is_file():
            return folder / ".env"
        if (folder / "pyproject.toml").is_file():
            return None
    return None


ENV_FILE = find_env_file()


class ModelProvider(StrEnum):
    """Where the 'brain' of each agent runs."""

    OPENAI = "openai"  # paid: OpenAI Responses API (default model gpt-6-luna)
    OLLAMA = "ollama"  # free: local open-weight model via OpenAI-compatible endpoint
    SCRIPTED = "scripted"  # deterministic test double: tests, CI, fault injection
    REPLAY = "replay"  # plays back a cassette recorded from live runs (RA_CASSETTE)


class SearchBackend(StrEnum):
    TAVILY = "tavily"  # free tier with an API key
    WIKIPEDIA = "wikipedia"  # keyless public API
    FIXTURE = "fixture"  # offline canned results (scripted mode, tests)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RA_",
        env_file=ENV_FILE,  # None: environment variables and defaults only
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
        hide_input_in_errors=True,  # never echo env values (secrets) in validation errors
    )

    # ------------------------------------------------------------------ models
    model_provider: ModelProvider = ModelProvider.SCRIPTED
    openai_api_key: SecretStr | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = "gpt-6-luna"
    # Cheaper, deterministic-ish judge can be a different model; same by default.
    judge_model: str | None = None
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen3:8b"
    model_timeout_s: float = 60.0

    # ------------------------------------------------------------------- tools
    search_backend: SearchBackend = SearchBackend.FIXTURE
    tavily_api_key: SecretStr | None = Field(default=None, alias="TAVILY_API_KEY")
    github_token: SecretStr | None = Field(default=None, alias="GITHUB_TOKEN")
    crossref_mailto: str | None = None  # polite-pool identification for Crossref
    http_user_agent: str = (
        "research-assistant/0.1 (+https://github.com/deep-skills-network/openai-agents-sdk)"
    )
    tool_timeout_s: float = 20.0
    http_max_retries: int = 3
    fetch_max_bytes: int = 200_000
    fetch_allowed_schemes: tuple[str, ...] = ("https",)

    # ----------------------------------------------------------------- budgets
    max_searches: int = Field(default=5, ge=1, le=20)
    max_turns: int = Field(default=8, ge=1, le=30)
    max_refinements: int = Field(default=2, ge=0, le=5)
    max_concurrency: int = Field(default=4, ge=1, le=16)
    max_cost_usd: float = Field(default=0.05, gt=0)
    # Record/replay of live runs ("cassettes"). See docs/testing-modes.md.
    cassette: str | None = None
    cassette_record: bool = False
    # Must stay below the hosting platform's hard limit (Vercel Hobby: 300 s).
    run_timeout_s: float = Field(default=240.0, gt=0)

    # ------------------------------------------------------------ observability
    log_level: str = "INFO"
    log_json: bool = False
    tracing_enabled: bool = True
    trace_include_sensitive_data: bool = False
    otel_endpoint: str | None = None  # e.g. http://localhost:4318/v1/traces

    # -------------------------------------------------------------- app / api
    data_dir: str = ".data"
    access_token: SecretStr | None = None  # shared token: local and demo only, never production
    rate_limit_per_minute: int = 5
    environment: str = "local"
    # Set automatically by Vercel ("1"). Used to enforce platform limits at start-up.
    on_vercel: bool = Field(default=False, alias="VERCEL")

    # ------------------------------------------------------ identity and roles
    # Sign-in with Clerk (ADR-0006). Setting the public key turns token checks on.
    clerk_jwt_key: str | None = None  # PEM public key: Clerk dashboard > API keys
    clerk_authorized_parties: tuple[str, ...] = ()  # UI origins, e.g. ["http://localhost:3000"]
    clerk_issuer: str | None = None  # your Clerk Frontend API URL (optional extra check)
    clerk_role_claim: str = "role"  # session-token claim that carries the role name
    # Roles and permissions (ADR-0007). Relative paths are from the project root.
    rbac_policy: str = "policy/rbac.yaml"
    # Role given to callers when Clerk is off (shared token or no auth). Local only.
    dev_role: str = "analyst"

    # ---------------------------------------------------------- knowledge base
    # Postgres + pgvector with row-level security (ADR-0011, docs/knowledge-base.md). Unset:
    # an in-memory knowledge base seeded from fixtures/kb, so nothing else is needed.
    # Must connect as the app role (ra_app), never the owner: start-up refuses otherwise.
    database_url: SecretStr | None = None
    # Saved chats (docs/saved-chats.md) use the same database, or memory when it is unset.
    # A deleted chat is hidden at once and removed for good by `chats purge` after this.
    chat_retention_days: int = Field(default=90, ge=1)

    # ------------------------------------------------------------- delivery
    delivery_dir: str = ".data/outbox"
    smtp_host: str | None = None  # e.g. localhost with Mailpit on 1025
    smtp_port: int = 1025
    delivery_recipient: str = "me@example.test"

    @model_validator(mode="after")
    def _check_consistency(self) -> Settings:
        if self.model_provider is ModelProvider.OPENAI and self.openai_api_key is None:
            raise ValueError("RA_MODEL_PROVIDER=openai requires OPENAI_API_KEY")
        if self.search_backend is SearchBackend.TAVILY and self.tavily_api_key is None:
            raise ValueError("RA_SEARCH_BACKEND=tavily requires TAVILY_API_KEY")
        if self.model_provider is ModelProvider.REPLAY and not self.cassette:
            raise ValueError("RA_MODEL_PROVIDER=replay requires RA_CASSETTE=<path to cassette>")
        if self.cassette_record and not self.cassette:
            raise ValueError("RA_CASSETTE_RECORD=true requires RA_CASSETTE=<path to write>")
        if self.cassette_record and self.model_provider is ModelProvider.REPLAY:
            raise ValueError("Cannot record while replaying; record from a live provider")
        if self.clerk_jwt_key and not self.clerk_authorized_parties:
            raise ValueError(
                "RA_CLERK_JWT_KEY needs RA_CLERK_AUTHORIZED_PARTIES (your UI origins), "
                "or tokens issued for any other app would be accepted"
            )
        if self.environment == "production":
            if not self.clerk_jwt_key:
                raise ValueError(
                    "RA_ENVIRONMENT=production requires Clerk sign-in (RA_CLERK_JWT_KEY)"
                )
            if self.access_token is not None:
                raise ValueError("RA_ACCESS_TOKEN is for local demos; remove it in production")
        if self.on_vercel and self.run_timeout_s > VERCEL_SAFE_TIMEOUT_S:
            raise ValueError(
                f"RA_RUN_TIMEOUT_S={self.run_timeout_s:.0f} is too close to Vercel's 300 s "
                f"function limit; use <= {VERCEL_SAFE_TIMEOUT_S:.0f} (case study FS-OPS-06)"
            )
        return self

    @property
    def auth_mode(self) -> str:
        if self.clerk_jwt_key:
            return "clerk"
        return "shared-token" if self.access_token is not None else "none"

    @property
    def uses_cassette(self) -> bool:
        return self.cassette_record or self.model_provider is ModelProvider.REPLAY

    @property
    def effective_concurrency(self) -> int:
        """Recording and replaying run sequentially so request order is reproducible."""
        return 1 if self.uses_cassette else self.max_concurrency

    @property
    def is_offline(self) -> bool:
        return (
            self.model_provider is ModelProvider.SCRIPTED
            and self.search_backend is SearchBackend.FIXTURE
        ) or self.model_provider is ModelProvider.REPLAY


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton. Tests build `Settings(...)` directly instead."""
    return Settings()
