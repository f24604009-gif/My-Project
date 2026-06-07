"""
Async HTTP client for the Google Fact Check Tools API.

Endpoint: GET https://factchecktools.googleapis.com/v1alpha1/claims:search
Auth:     plain `key` query parameter
"""

from __future__ import annotations

import httpx

from services.exceptions import APITimeoutError, ExternalServiceError

_FACT_CHECK_URL = (
    "https://factchecktools.googleapis.com/v1alpha1/claims:search"
)
_TIMEOUT_SECONDS = 10.0


async def search(query: str, api_key: str) -> list[dict]:
    """Query the Google Fact Check Tools API and return the raw claims list.

    Args:
        query:   The search string (claim text or domain name).
        api_key: Google API key value (plain string, not SecretStr).

    Returns:
        A list of Claim dicts as returned by the API, or an empty list
        when the API response body contains no `"claims"` key.

    Raises:
        APITimeoutError:      If the request exceeds _TIMEOUT_SECONDS.
        ExternalServiceError: For any non-2xx HTTP status or network failure.
    """
    params = {"query": query, "key": api_key}

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            response = await client.get(_FACT_CHECK_URL, params=params)
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise APITimeoutError(
            "The request to the Google Fact Check API timed out."
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise ExternalServiceError(
            f"Google Fact Check API returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        # Covers ConnectError, DNSError, etc.
        raise ExternalServiceError(
            f"Could not reach the Google Fact Check API: {exc}"
        ) from exc

    data: dict = response.json()
    return data.get("claims", [])
