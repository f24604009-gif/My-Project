"""
Application settings loaded from environment variables.

Required env vars:
  GOOGLE_FACT_CHECK_API_KEY  — Google Fact Check Tools API key (SecretStr)

Optional env vars:
  FRONTEND_ORIGIN            — Allowed CORS origin (default: http://localhost:3000)
"""

import logging
from urllib.parse import urlparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr

logger = logging.getLogger(__name__)

_DEFAULT_ORIGIN = "http://localhost:3000"


def _is_valid_origin(value: str) -> bool:
    """Return True if *value* looks like a syntactically valid HTTP(S) origin."""
    try:
        parsed = urlparse(value)
        return bool(parsed.scheme in ("http", "https") and parsed.netloc)
    except Exception:
        return False


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # API key stored as SecretStr so it never appears in repr() / logs.
    GOOGLE_FACT_CHECK_API_KEY: SecretStr = SecretStr("")

    FRONTEND_ORIGIN: str = _DEFAULT_ORIGIN

    @field_validator("FRONTEND_ORIGIN", mode="before")
    @classmethod
    def validate_frontend_origin(cls, v: str) -> str:
        if not _is_valid_origin(v):
            logger.warning(
                "FRONTEND_ORIGIN %r is not a valid origin — "
                "falling back to %s",
                v,
                _DEFAULT_ORIGIN,
            )
            return _DEFAULT_ORIGIN
        return v


# Singleton imported by other modules.
settings = Settings()
