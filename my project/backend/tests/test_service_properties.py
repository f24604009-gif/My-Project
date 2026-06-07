"""
Property-based and example-based tests for the service and validation layers.

Covers:
  - Property 1: Valid inputs always produce a FactCheckResult
  - Property 2: Whitespace-only claims are rejected
  - Property 3: Invalid URLs are rejected
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st
from unittest.mock import AsyncMock, patch

from models.schemas import ClaimRequest, CredibilityScore, URLRequest
from services import fact_check_service

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_valid_url(s: str) -> bool:
    from urllib.parse import urlparse
    try:
        p = urlparse(s)
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False


def _mock_search_empty():
    """Return a mock for google_api_client.search that always returns []."""
    mock = AsyncMock(return_value=[])
    return mock


def _mock_search_with_claims():
    """Return a mock that returns a single positive claim."""
    claims = [
        {
            "claimReview": [
                {
                    "publisher": {"name": "Test Org"},
                    "textualRating": "True",
                    "url": "https://example.com",
                }
            ]
        }
    ]
    return AsyncMock(return_value=claims)


# ---------------------------------------------------------------------------
# Property 1: Valid inputs always produce a FactCheckResult
# Feature: fake-information-tracker, Property 1: valid inputs always produce a FactCheckResult
# ---------------------------------------------------------------------------

@given(claim=st.text(min_size=1).filter(lambda s: s.strip() and len(s.strip()) <= 500))
@hyp_settings(max_examples=100)
@pytest.mark.asyncio
async def test_valid_claim_returns_fact_check_result(claim: str) -> None:
    """Any non-empty, non-whitespace claim must produce a valid FactCheckResult."""
    # Feature: fake-information-tracker, Property 1: valid inputs always produce a FactCheckResult
    with patch(
        "services.fact_check_service.google_api_client.search",
        new=_mock_search_empty(),
    ):
        result = await fact_check_service.check_claim(claim.strip(), api_key="test-key")

    assert result.score in (CredibilityScore.high, CredibilityScore.mixed, CredibilityScore.low)
    assert len(result.entries) <= 3
    assert isinstance(result.message, str)


@given(
    url=st.one_of(
        st.just("http://example.com"),
        st.just("https://news.bbc.co.uk"),
        st.just("http://localhost:3000"),
    )
)
@hyp_settings(max_examples=10)
@pytest.mark.asyncio
async def test_valid_url_returns_fact_check_result(url: str) -> None:
    """Any syntactically valid http/https URL must produce a valid FactCheckResult."""
    # Feature: fake-information-tracker, Property 1: valid inputs always produce a FactCheckResult
    with patch(
        "services.fact_check_service.google_api_client.search",
        new=_mock_search_empty(),
    ):
        result = await fact_check_service.check_url(url, api_key="test-key")

    assert result.score in (CredibilityScore.high, CredibilityScore.mixed, CredibilityScore.low)
    assert len(result.entries) <= 3


# ---------------------------------------------------------------------------
# Property 2: Whitespace-only claims are rejected
# Feature: fake-information-tracker, Property 2: whitespace-only claims are rejected
# ---------------------------------------------------------------------------

@given(
    claim=st.text(
        alphabet=st.characters(whitelist_categories=("Zs", "Cc")),
        min_size=1,
    )
)
@hyp_settings(max_examples=100)
def test_whitespace_only_claim_raises_value_error(claim: str) -> None:
    """Any whitespace-only string must be rejected by ClaimRequest validation."""
    # Feature: fake-information-tracker, Property 2: whitespace-only claims are rejected
    with pytest.raises(Exception):
        ClaimRequest(claim=claim)


def test_empty_string_claim_is_rejected() -> None:
    with pytest.raises(Exception):
        ClaimRequest(claim="")


def test_whitespace_string_claim_is_rejected() -> None:
    with pytest.raises(Exception):
        ClaimRequest(claim="   \t\n  ")


def test_claim_over_500_chars_is_rejected() -> None:
    with pytest.raises(Exception):
        ClaimRequest(claim="a" * 501)


# ---------------------------------------------------------------------------
# Property 3: Invalid URLs are rejected
# Feature: fake-information-tracker, Property 3: invalid URLs are rejected
# ---------------------------------------------------------------------------

@given(url=st.text().filter(lambda s: not _is_valid_url(s)))
@hyp_settings(max_examples=100)
def test_invalid_url_raises_value_error(url: str) -> None:
    """Any string that fails URL validation must be rejected by URLRequest."""
    # Feature: fake-information-tracker, Property 3: invalid URLs are rejected
    with pytest.raises(Exception):
        URLRequest(url=url)


@pytest.mark.parametrize("bad_url", [
    "",
    "not-a-url",
    "ftp://example.com",
    "//missing-scheme.com",
    "http://",
    "https://",
    "javascript:alert(1)",
])
def test_specific_invalid_urls_are_rejected(bad_url: str) -> None:
    with pytest.raises(Exception):
        URLRequest(url=bad_url)


@pytest.mark.parametrize("good_url", [
    "http://example.com",
    "https://www.bbc.co.uk/news",
    "http://localhost:8080/path",
])
def test_valid_urls_are_accepted(good_url: str) -> None:
    req = URLRequest(url=good_url)
    assert req.url == good_url
