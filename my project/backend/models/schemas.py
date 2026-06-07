"""
Pydantic data models shared across the backend.
"""

from __future__ import annotations

from enum import Enum
from urllib.parse import urlparse

from pydantic import BaseModel, field_validator


class CredibilityScore(str, Enum):
    high = "high"
    mixed = "mixed"
    low = "low"


class ClaimRequest(BaseModel):
    claim: str

    @field_validator("claim")
    @classmethod
    def claim_must_be_non_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError(
                "claim must be between 1 and 500 non-whitespace characters"
            )
        if len(stripped) > 500:
            raise ValueError(
                "claim must be between 1 and 500 non-whitespace characters"
            )
        return stripped


class URLRequest(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def url_must_be_valid(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(
                "url must have an http or https scheme and a non-empty host"
            )
        return v


class ExplanationEntry(BaseModel):
    organization: str
    rating: str
    url: str | None = None


class FactCheckResult(BaseModel):
    score: CredibilityScore
    entries: list[ExplanationEntry]
    message: str
