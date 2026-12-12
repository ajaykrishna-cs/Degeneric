"""Application configuration, read from environment variables.

Field names map to upper-case environment variables (``app_env`` -> ``APP_ENV``).
Values are validated at startup: a bad port or log level stops the process
instead of failing later inside a request.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Runtime settings for the API service."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Degeneric API"
    version: str = "0.1.0"
    app_env: Environment = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Ingestion limits.
    browser_timeout_ms: int = Field(default=30_000, ge=1_000, le=120_000)
    max_upload_mb: int = Field(default=25, ge=1, le=200)
    # Never enable in production. It lets ingestion reach loopback and private
    # addresses, which removes the SSRF protection. Tests use it with a local
    # controlled server; the default must stay false.
    allow_private_network: bool = False
    ingestion_storage_dir: str | None = None
    ingestion_job_ttl_seconds: int = Field(default=3600, ge=60, le=86_400)
    ingestion_max_workers: int = Field(default=2, ge=1, le=8)
    ingestion_settle_ms: int = Field(default=800, ge=0, le=10_000)
    ingestion_max_screenshot_height: int = Field(default=8000, ge=1000, le=20_000)
    ingestion_max_redirects: int = Field(default=5, ge=0, le=20)

    # Screenshot uploads (Phase 5). These are hard limits: an image over any
    # one of them is rejected before it is decoded into full memory. The
    # stored file is always re-encoded to PNG.
    screenshot_max_mb: int = Field(default=5, ge=1, le=25)
    screenshot_max_width: int = Field(default=2560, ge=320, le=7680)
    screenshot_max_height: int = Field(default=6000, ge=320, le=20_000)
    screenshot_max_pixels: int = Field(default=10_000_000, ge=100_000, le=60_000_000)
    screenshot_max_workers: int = Field(default=1, ge=1, le=4)

    # Design intelligence reasoning (Phase 4). The default is "none": the
    # deterministic rules build every recommendation. Set the provider name to
    # "openai_compatible" (or "openai") for any compatible chat-completions
    # endpoint. A missing key leaves the rules in charge; it never fails a job.
    ai_provider: str = "none"
    ai_api_key: str | None = None
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: int = Field(default=20, ge=2, le=120)
    ai_max_retries: int = Field(default=1, ge=0, le=3)
    ai_max_output_tokens: int = Field(default=1200, ge=128, le=4000)
    # Estimated prices per million tokens, used only for the report's cost note.
    ai_input_cost_per_million: float = Field(default=0.0, ge=0.0)
    ai_output_cost_per_million: float = Field(default=0.0, ge=0.0)

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS origins as a list. ``*`` is allowed for local experiments."""
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached; override in tests)."""
    return Settings()
