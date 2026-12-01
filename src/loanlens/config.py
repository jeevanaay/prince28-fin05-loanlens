"""All settings come from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from loanlens.db.url import to_asyncpg_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "loanlens"

    # Required settings: the application refuses to start if these are missing.
    app_env: Literal["local", "ci", "production"]
    database_url: str
    test_database_url: str | None = None

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    data_file: Path = Path("data/sample_records.json")
    # LLM provider settings
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""

    llm_primary_model: str = "gemini-3.5-flash-lite"
    llm_fallback_model: str = "openai/gpt-oss-20b"

    llm_primary_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    llm_fallback_base_url: str = "https://api.groq.com/openai/v1"

    llm_timeout_seconds: float = 30.0
    usd_inr: float = 95.0
    prompts_dir: Path = Path("prompts")
    # Queue and worker (Day 10). One Redis; the worker is a second process running the same code.
    redis_url: str = "redis://localhost:6379"
    manifest_file: Path = Path("data/manifest.jsonl")
    admin_token: str = ""  # whoever sends this in X-Admin-Token may start an ingestion
    worker_in_api: bool = False  # True where no separate worker service exists (free hosting)
    ingest_concurrency: int = 2  # documents a worker handles at the same time
    ingest_rpm: float = 12.0  # model calls per minute, shared by those documents
    ingest_job_timeout: int = 60  # seconds; a longer job is stopped and tried again
    # Chunking (Day 11). Sizes are in tokens: about 4 characters each.
    ingest_max_tries: int = 3
    chunk_strategy: Literal["fixed", "structure"] = "structure"
    chunk_tokens: int = 400  # the most a chunk may hold
    chunk_overlap: int = 60  # tokens repeated between neighbours (fixed strategy only)

    # Embeddings (Day 12). The Gemini key is used unless EMBED_API_KEY is set.
    embed_model: str = "gemini-embedding-001"
    embed_dims: int = 768  # The model makes 3072 numbers; we keep the first 768
    embed_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    embed_api_key: str = ""
    embed_batch: int = 16  # Texts per request
    embed_tpm: int = 25000  # Tokens per minute

    db_pool_size: int = 5
    db_max_overflow: int = 5

    @field_validator("database_url")
    @classmethod
    def _asyncpg(cls, value: str) -> str:
        return to_asyncpg_url(value)

    @field_validator("test_database_url")
    @classmethod
    def _asyncpg_test(cls, value: str | None) -> str | None:
        return to_asyncpg_url(value) if value else value


@lru_cache
def get_settings() -> Settings:
    """Build the settings once and reuse them."""
    return Settings()
