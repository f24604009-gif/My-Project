"""
Business logic layer for fact-checking claims and URLs.

Orchestrates the Google API client and the scoring service to produce a
FactCheckResult for any user-supplied claim text or URL.
"""

from __future__ import annotations

from urllib.parse import urlparse

from services import google_api_client, scoring
from models.schemas import FactCheckResult


async def check_claim(claim: str, api_key: str) -> FactCheckResult:
    """Fact-check a text claim.

    Args:
        claim:   Non-empty claim string (already validated by Pydantic).
        api_key: Google Fact Check API key value.

    Returns:
        A FactCheckResult with a credibility score, up to 3 explanation
        entries, and a human-readable message.

    Raises:
        APITimeoutError:      Propagated from google_api_client.search.
        ExternalServiceError: Propagated from google_api_client.search.
    """
    claims = await google_api_client.search(query=claim, api_key=api_key)
    score, entries = scoring.derive_score(claims)

    if not entries:
        message = "No matching fact-checks were found for your input."
    else:
        message = f"Found {len(entries)} fact-check result(s)."

    return FactCheckResult(score=score, entries=entries, message=message)


async def check_url(url: str, api_key: str) -> FactCheckResult:
    """Fact-check a URL by querying its domain against the fact-check API.

    Args:
        url:     Syntactically valid URL string (already validated by Pydantic).
        api_key: Google Fact Check API key value.

    Returns:
        A FactCheckResult with a credibility score, up to 3 explanation
        entries, and a human-readable message.

    Raises:
        APITimeoutError:      Propagated from google_api_client.search.
        ExternalServiceError: Propagated from google_api_client.search.
    """
    parsed = urlparse(url)
    query = parsed.netloc  # e.g. "www.example.com"

    claims = await google_api_client.search(query=query, api_key=api_key)
    score, entries = scoring.derive_score(claims)

    if not entries:
        message = "No matching fact-checks were found for your input."
    else:
        message = f"Found {len(entries)} fact-check result(s)."

    return FactCheckResult(score=score, entries=entries, message=message)
