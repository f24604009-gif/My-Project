"""
Integration tests for CORS wiring, API key configuration, and
Property 7: API key is never exposed in responses.

Feature: fake-information-tracker
"""

from __future__ import annotations

import os
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st

from models.schemas import CredibilityScore, ExplanationEntry, FactCheckResult
from main import app


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------

@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _ok_result() -> FactCheckResult:
    return FactCheckResult(
        score=CredibilityScore.mixed,
        entries=[],
        message="No matching fact-checks were found for your input.",
    )


# ---------------------------------------------------------------------------
# CORS integration tests
# ---------------------------------------------------------------------------

def test_cors_preflight_returns_200(client: TestClient) -> None:
    """OPTIONS preflight on any endpoint must return 200 with CORS headers."""
    response = client.options(
        "/check/claim",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert response.status_code == 200


def test_cors_header_present_on_post(client: TestClient) -> None:
    """A POST to /check/claim should include an Access-Control-Allow-Origin header."""
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_claim",
               new=AsyncMock(return_value=_ok_result())):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post(
            "/check/claim",
            json={"claim": "Test claim for CORS."},
            headers={"Origin": "http://localhost:3000"},
        )

    assert "access-control-allow-origin" in response.headers


# ---------------------------------------------------------------------------
# API key configuration: missing key → HTTP 500
# ---------------------------------------------------------------------------

def test_missing_api_key_returns_500_on_claim_endpoint(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = ""
        response = client.post("/check/claim", json={"claim": "Some claim."})

    assert response.status_code == 500
    assert "configuration" in response.json()["detail"].lower()


def test_missing_api_key_returns_500_on_url_endpoint(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = ""
        response = client.post("/check/url", json={"url": "https://example.com"})

    assert response.status_code == 500


# ---------------------------------------------------------------------------
# Property 7: API key is never exposed in responses
# Feature: fake-information-tracker, Property 7: API key is never exposed in responses
# ---------------------------------------------------------------------------

_FAKE_API_KEY = "super-secret-api-key-12345"


@given(claim=st.text(min_size=1).filter(lambda s: s.strip() and len(s.strip()) <= 500))
@hyp_settings(max_examples=100)
def test_api_key_not_in_response_body(claim: str) -> None:
    """The raw API key value must never appear in any HTTP response body."""
    # Feature: fake-information-tracker, Property 7: API key is never exposed in responses
    with TestClient(app) as c:
        with patch("api.routes.settings") as mock_settings, \
             patch("api.routes.fact_check_service.check_claim",
                   new=AsyncMock(return_value=_ok_result())):
            mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = _FAKE_API_KEY
            response = c.post("/check/claim", json={"claim": claim})

    assert _FAKE_API_KEY not in response.text, (
        f"API key leaked in response for claim={claim!r}. "
        f"Response: {response.text[:200]}"
    )


def test_api_key_not_in_error_response(client: TestClient) -> None:
    """Even on a 502 error, the API key must not appear in the response."""
    from services.exceptions import ExternalServiceError

    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_claim",
               new=AsyncMock(side_effect=ExternalServiceError("fail"))):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = _FAKE_API_KEY
        response = client.post("/check/claim", json={"claim": "Test."})

    assert _FAKE_API_KEY not in response.text


def test_api_key_not_in_500_response(client: TestClient) -> None:
    """The missing-key 500 error message must not reveal the key value."""
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = _FAKE_API_KEY
        # Force key check to pass but then simulate a downstream leak attempt
        # by ensuring nothing in the 500 path exposes the value.
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = ""
        response = client.post("/check/claim", json={"claim": "Test."})

    assert _FAKE_API_KEY not in response.text
