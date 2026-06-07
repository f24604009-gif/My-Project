"""
Unit tests for api/routes.py route handlers.

Tests HTTP status codes and response shapes for:
  - Missing API key → HTTP 500
  - ExternalServiceError → HTTP 502
  - APITimeoutError → HTTP 504
  - Invalid input → HTTP 422
  - Valid input → HTTP 200
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from main import app
from models.schemas import CredibilityScore, ExplanationEntry, FactCheckResult
from services.exceptions import APITimeoutError, ExternalServiceError


# ---------------------------------------------------------------------------
# Fixture: synchronous TestClient (httpx-backed)
# ---------------------------------------------------------------------------

@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Helper: build a FactCheckResult
# ---------------------------------------------------------------------------

def _ok_result() -> FactCheckResult:
    return FactCheckResult(
        score=CredibilityScore.mixed,
        entries=[
            ExplanationEntry(
                organization="Test Org",
                rating="Mixed",
                url="https://example.com",
            )
        ],
        message="Found 1 fact-check result(s).",
    )


# ---------------------------------------------------------------------------
# POST /check/claim
# ---------------------------------------------------------------------------

def test_check_claim_returns_200_with_valid_input(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_claim", new=AsyncMock(return_value=_ok_result())):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": "The earth is round."})

    assert response.status_code == 200
    data = response.json()
    assert data["score"] in ("high", "mixed", "low")
    assert isinstance(data["entries"], list)
    assert "message" in data


def test_check_claim_returns_422_for_empty_claim(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": ""})

    assert response.status_code == 422


def test_check_claim_returns_422_for_whitespace_only_claim(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": "   "})

    assert response.status_code == 422


def test_check_claim_returns_422_for_claim_over_500_chars(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": "x" * 501})

    assert response.status_code == 422


def test_check_claim_returns_500_when_api_key_missing(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = ""
        response = client.post("/check/claim", json={"claim": "Some claim."})

    assert response.status_code == 500
    assert "configuration" in response.json()["detail"].lower()


def test_check_claim_returns_502_on_external_service_error(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_claim",
               new=AsyncMock(side_effect=ExternalServiceError("down"))):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": "Some claim."})

    assert response.status_code == 502


def test_check_claim_returns_504_on_timeout(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_claim",
               new=AsyncMock(side_effect=APITimeoutError("timeout"))):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/claim", json={"claim": "Some claim."})

    assert response.status_code == 504


# ---------------------------------------------------------------------------
# POST /check/url
# ---------------------------------------------------------------------------

def test_check_url_returns_200_with_valid_url(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_url", new=AsyncMock(return_value=_ok_result())):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/url", json={"url": "https://www.bbc.co.uk"})

    assert response.status_code == 200


def test_check_url_returns_422_for_invalid_url(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/url", json={"url": "not-a-url"})

    assert response.status_code == 422


def test_check_url_returns_422_for_ftp_url(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/url", json={"url": "ftp://example.com"})

    assert response.status_code == 422


def test_check_url_returns_500_when_api_key_missing(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings:
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = ""
        response = client.post("/check/url", json={"url": "https://example.com"})

    assert response.status_code == 500


def test_check_url_returns_502_on_external_service_error(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_url",
               new=AsyncMock(side_effect=ExternalServiceError("down"))):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/url", json={"url": "https://example.com"})

    assert response.status_code == 502


def test_check_url_returns_504_on_timeout(client: TestClient) -> None:
    with patch("api.routes.settings") as mock_settings, \
         patch("api.routes.fact_check_service.check_url",
               new=AsyncMock(side_effect=APITimeoutError("timeout"))):
        mock_settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value.return_value = "valid-key"
        response = client.post("/check/url", json={"url": "https://example.com"})

    assert response.status_code == 504
