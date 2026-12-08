"""Application settings, validated once at start-up (fail fast on missing or weak secrets)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = Field(..., description="postgresql+psycopg://user:pass@host:port/db")
    jwt_secret: str = Field(..., min_length=32)
    public_origin: str = "http://localhost:3870"
    cookie_secure: bool = False
    storage_dir: str = "var/storage"
    max_upload_mb: int = 15

    # Demo mode: demo accounts are read-only and the data is reset every night.
    demo_mode: bool = False
    demo_reset_time: str = "05:10"  # Europe/Berlin
    demo_password: str = "Demo-VertragsPilot-2026"  # noqa: S105 - public demo password, read-only accounts
    seed_private_password: str = ""  # password of the private (writable) accounts; empty = random, printed once

    # AI: provider behind an interface; "stub" is deterministic and needs no key.
    llm_provider: Literal["stub", "openai"] = "stub"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    llm_daily_budget_cents: int = 50  # hard global cap per day for real provider spend
    embedder: Literal["hashing", "openai"] = "hashing"

    # Jobs: tests run extraction inline, otherwise the worker picks jobs from PostgreSQL.
    jobs_inline: bool = False

    login_rate_per_minute: int = 10
    trust_proxy_headers: bool = False
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.app_env == "production":
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
            if "CHANGE_ME" in self.jwt_secret:
                raise ValueError("JWT_SECRET still holds the placeholder")
        return self

    @property
    def effective_llm_provider(self) -> str:
        return "openai" if self.llm_provider == "openai" and self.openai_api_key else "stub"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
