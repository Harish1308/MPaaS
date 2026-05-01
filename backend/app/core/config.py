"""Centralised, type-safe configuration loaded from environment."""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration for the API and workers.

    Values are read from environment variables (or `.env` in dev). Keep
    secrets here — never hard-code them in modules.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ----- App -----
    app_name: str = "mpaas"
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173"

    # ----- Security -----
    jwt_secret_key: str = Field(default="change-me", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # ----- DB -----
    database_url: str = (
        "postgresql+asyncpg://mpaas:mpaas_pw@postgres:5432/mpaas"
    )
    sync_database_url: str = (
        "postgresql+psycopg2://mpaas:mpaas_pw@postgres:5432/mpaas"
    )

    # ----- Redis -----
    redis_url: str = "redis://redis:6379/0"
    rate_limit_per_minute: int = 60

    # ----- Celery -----
    celery_broker_url: str = "amqp://mpaas:mpaas_pw@rabbitmq:5672//"
    celery_result_backend: str = "redis://redis:6379/1"

    # ----- MinIO -----
    minio_endpoint: str = "minio:9000"
    minio_public_endpoint: str = "http://localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin123"
    minio_bucket_uploads: str = "mpaas-uploads"
    minio_bucket_artifacts: str = "mpaas-artifacts"
    minio_use_ssl: bool = False

    # ----- Uploads -----
    max_upload_size_mb: int = 200
    chunk_size_mb: int = 5

    # ----- Derived -----
    @computed_field  # type: ignore[misc]
    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @computed_field  # type: ignore[misc]
    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @computed_field  # type: ignore[misc]
    @property
    def chunk_size_bytes(self) -> int:
        return self.chunk_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
