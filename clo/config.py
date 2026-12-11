"""
Standalone Configuration & Environment Settings for the CLO Agent Service.

Centralizes service identity, semantic version, HTTP runtime parameters,
CORS origins for external clients (including BIQOS/ECC), and external adapter endpoints.
Zero dependencies outside Pydantic and the Python standard library.
"""

from __future__ import annotations

from functools import lru_cache
import os
from typing import List
from pydantic import BaseModel, Field

from . import CLO_SERVICE_NAME, __version__


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


def _parse_float(value: str | None, default: float) -> float:
    if value is None or not value.strip():
        return default
    try:
        return float(value.strip())
    except ValueError:
        return default


def _parse_csv(value: str | None, default: List[str]) -> List[str]:
    if value is None:
        return list(default)
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items


class CLOConfig(BaseModel):
    """Typed runtime configuration for the standalone CLO Agent."""

    service_name: str = Field(default=CLO_SERVICE_NAME)
    version: str = Field(default=__version__)
    environment: str = Field(default="development")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8085)
    default_jurisdiction: str = Field(default="India")
    request_timeout_seconds: float = Field(default=10.0)
    cors_allowed_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    mdu_base_url: str = Field(default="https://parakosha.blackholeinfiverse.com")
    tantra_execution_url: str = Field(default="http://localhost:3003")
    vajra_url: str = Field(default="http://localhost:8080")
    nyai_url: str = Field(default="http://127.0.0.1:8000")
    insightflow_url: str = Field(default="http://localhost:3005/api/v1/telemetry")
    insightflow_api_key: str = Field(default="DEMO_INSIGHTFLOW_KEY")
    insightflow_enabled: bool = Field(default=False)


def load_settings() -> CLOConfig:
    """Builds a fresh CLOConfig instance from process environment variables."""
    default_cors = ["http://localhost:5173", "http://127.0.0.1:5173"]
    return CLOConfig(
        service_name=os.getenv("CLO_SERVICE_NAME") or CLO_SERVICE_NAME,
        version=os.getenv("CLO_VERSION") or __version__,
        environment=os.getenv("CLO_ENV") or "development",
        host=os.getenv("CLO_HOST") or "127.0.0.1",
        port=_parse_int(os.getenv("CLO_PORT"), 8085),
        default_jurisdiction=os.getenv("CLO_DEFAULT_JURISDICTION") or "India",
        request_timeout_seconds=_parse_float(os.getenv("CLO_REQUEST_TIMEOUT_SECONDS"), 10.0),
        cors_allowed_origins=_parse_csv(os.getenv("CLO_CORS_ORIGINS"), default_cors),
        mdu_base_url=os.getenv("CLO_MDU_URL") or os.getenv("MDU_BASE_URL") or "https://parakosha.blackholeinfiverse.com",
        tantra_execution_url=os.getenv("CLO_TANTRA_URL") or os.getenv("TANTRA_URL") or "http://localhost:3003",
        vajra_url=os.getenv("CLO_VAJRA_URL") or os.getenv("VAJRA_URL") or "http://localhost:8080",
        nyai_url=os.getenv("CLO_NYAI_URL") or os.getenv("NYAI_URL") or "http://127.0.0.1:8000",
        insightflow_url=os.getenv("INSIGHTFLOW_URL") or "http://localhost:3005/api/v1/telemetry",
        insightflow_api_key=os.getenv("INSIGHTFLOW_API_KEY") or "DEMO_INSIGHTFLOW_KEY",
        insightflow_enabled=_parse_bool(os.getenv("INSIGHTFLOW_ENABLED"), False),
    )


@lru_cache(maxsize=1)
def get_settings() -> CLOConfig:
    """Returns the cached CLOConfig settings for the running process."""
    return load_settings()


def reset_settings_cache() -> None:
    """Clears the cached settings (intended for isolated test suites)."""
    get_settings.cache_clear()
