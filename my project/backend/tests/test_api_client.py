"""
Unit tests for services/google_api_client.py.

Uses httpx's built-in MockTransport / respx-style patching via
unittest.mock to simulate API responses without real network calls.
"""

from __future__ import annotations

import json

import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from services.exceptions import APITimeoutError, ExternalServiceError
from services import google_api_client


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_response(status_code: int, body: dict | None = None) -> httpx.Response:
    """Build a minimal httpx.Response for mocking."""
    content = json.dumps(body or {}).encode()
    return httpx.Response(status_code, content=content)


# ---------------------------------------------------------------------------
# Tests: happy path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_returns_claims_list() -> None:
    """A 200 response with claims returns the claims list."""
    claims_payload = {
        "claims": [
            {
                "text": "Example claim",
                "claimReview": [
                    {
                        "publisher": {"name": "Test Org"},
                        "textualRating": "True",
                        "url": "https://example.com",
                    }
                ],
            }
        ]
    }

    mock_response = _make_response(200, claims_payload)
    mock_response.raise_for_status = MagicMock()  # should not raise

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await google_api_client.search("test query", "fake-api-key")

    assert result == claims_payload["claims"]


@pytest.mark.asyncio
async def test_search_returns_empty_list_when_no_claims_key() -> None:
    """A 200 response with an empty object (no 'claims' key) returns []."""
    mock_response = _make_response(200, {})
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await google_api_client.search("nothing found", "fake-api-key")

    assert result == []


# ---------------------------------------------------------------------------
# Tests: error conditions
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_raises_api_timeout_error_on_timeout() -> None:
    """httpx.TimeoutException must be converted to APITimeoutError."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(
            side_effect=httpx.TimeoutException("timed out")
        )
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        with pytest.raises(APITimeoutError):
            await google_api_client.search("query", "key")


@pytest.mark.asyncio
async def test_search_raises_external_service_error_on_http_error() -> None:
    """A non-2xx HTTP status must be converted to ExternalServiceError."""
    # Build a real httpx.HTTPStatusError
    request = httpx.Request("GET", "https://example.com")
    error_response = httpx.Response(403, request=request)
    http_error = httpx.HTTPStatusError(
        "403 Forbidden", request=request, response=error_response
    )

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=http_error)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        with pytest.raises(ExternalServiceError):
            await google_api_client.search("query", "key")


@pytest.mark.asyncio
async def test_search_raises_external_service_error_on_connection_error() -> None:
    """A network-level connection failure must be converted to ExternalServiceError."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(
            side_effect=httpx.ConnectError("connection refused")
        )
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        with pytest.raises(ExternalServiceError):
            await google_api_client.search("query", "key")
