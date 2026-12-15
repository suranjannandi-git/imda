"""Typed application settings (pydantic-settings). Every field is read from the environment."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEPLOYED_ENVIRONMENTS = {"production", "staging"}
DEFAULT_DATABASE_URL = "sqlite:///./app.db"
DEMO_PASSWORD = "ChangeMe!2026Demo"  # local demo only; mirrors SEED_DEFAULT_PASSWORD in dev.env


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    database_url: str = DEFAULT_DATABASE_URL
    cors_origins: str = "http://localhost:5173"
    session_absolute_lifetime_seconds: int = Field(default=28800, ge=60)
    session_inactivity_timeout_seconds: int = Field(default=1800, ge=30)
    bcrypt_rounds: int = Field(default=12, ge=12, le=16)
    login_max_failures: int = Field(default=10, ge=1)
    login_window_seconds: int = Field(default=900, ge=1)
    seed_on_start: bool = True
    seed_default_password: str = ""
    log_level: str = "INFO"

    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_echo: bool = False

    adapter_mode: str = "local_double"
    adapter_timeout_seconds: float = 10.0
    supplier_lifecycle_base_url: str = ""
    supplier_lifecycle_credential_ref: str = ""
    mdg_base_url: str = ""
    mdg_credential_ref: str = ""
    itsm_base_url: str = ""
    itsm_credential_ref: str = ""
    official_sources_base_url: str = ""
    official_sources_credential_ref: str = ""
    notification_base_url: str = ""
    notification_credential_ref: str = ""

    worker_threads: int = Field(default=4, ge=1)
    retry_sweep_interval_seconds: int = Field(default=60, ge=1)
    otel_exporter_otlp_endpoint: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_deployed(self) -> bool:
        return self.environment.lower() in DEPLOYED_ENVIRONMENTS

    @property
    def docs_enabled(self) -> bool:
        return self.environment.lower() in {"development", "local", "test"}

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @model_validator(mode="after")
    def _validate_environment(self) -> Settings:
        if not self.seed_default_password and not self.is_deployed:
            # Same value as backend/dev.env; local/dev/test only, never applied when deployed.
            self.seed_default_password = DEMO_PASSWORD
        if "*" in self.cors_origins_list:
            raise ValueError("CORS_ORIGINS must be an explicit allow-list, not '*'")
        if self.adapter_mode not in {"local_double", "http"}:
            raise ValueError("ADAPTER_MODE must be local_double or http")
        if self.is_deployed:
            explicit = self.model_fields_set
            missing = [
                name.upper()
                for name in (
                    "database_url",
                    "session_absolute_lifetime_seconds",
                    "session_inactivity_timeout_seconds",
                )
                if name not in explicit
            ]
            if missing:
                raise ValueError(f"Missing required settings for {self.environment}: {', '.join(missing)}")
            if self.is_sqlite:
                raise ValueError("DATABASE_URL must point at PostgreSQL when deployed")
            if self.adapter_mode == "local_double":
                raise ValueError("ADAPTER_MODE=local_double is not permitted when deployed")
            urls = [
                self.supplier_lifecycle_base_url,
                self.mdg_base_url,
                self.itsm_base_url,
                self.official_sources_base_url,
                self.notification_base_url,
            ]
            if not all(urls):
                raise ValueError("Every adapter *_BASE_URL is required when ADAPTER_MODE=http in a deployed environment")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
