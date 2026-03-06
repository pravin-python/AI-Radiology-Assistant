"""
Application settings loaded from environment variables.

Uses Pydantic BaseSettings for type-safe configuration with .env support.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve the .env file relative to the project root
# (two levels up from this file).
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Centralised, type-safe application configuration."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Application ────────────────────────────────────────
    app_name: str = "AI Radiology Assistant"
    app_env: Literal["development", "staging", "production"] = "development"
    app_debug: bool = True
    backend_port: int = 8000
    frontend_url: str = "http://localhost:3000"
    cors_origins: list[str] = ["http://localhost:3000"]
    log_level: str = "INFO"

    # ── LLM Providers ─────────────────────────────────────
    default_llm_provider: Literal["anthropic", "google", "groq"] = "groq"
    anthropic_api_key: str = ""
    google_api_key: str = ""
    groq_api_key: str = ""

    # ── Embedding ──────────────────────────────────────────
    embedding_provider: Literal["cohere", "openai"] = "cohere"
    cohere_api_key: str = ""
    openai_api_key: str = ""
    embedding_model: str = "embed-english-v3.0"
    embedding_dimension: int = 1024

    # ── Qdrant ─────────────────────────────────────────────
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "radiology_docs"

    # ── Search APIs ────────────────────────────────────────
    tavily_api_key: str = ""
    exa_api_key: str = ""

    # ── Validators ─────────────────────────────────────────
    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return json.loads(v)
        return v


# Singleton instance — import this everywhere.
settings = Settings()
