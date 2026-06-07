"""
Tests for services/scoring.py.

Covers:
  - Property 4: Scoring reflects majority rating   (Hypothesis)
  - Property 5: Rating normalization is case-insensitive  (Hypothesis)
  - Example-based unit tests for derive_score edge cases
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st

from models.schemas import CredibilityScore
from services.scoring import (
    NEGATIVE_KEYWORDS,
    POSITIVE_KEYWORDS,
    classify_rating,
    derive_score,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

ALL_KNOWN_RATINGS = sorted(POSITIVE_KEYWORDS | NEGATIVE_KEYWORDS)


def _make_claim(rating: str) -> dict:
    """Build a minimal Claim dict with a single ClaimReview."""
    return {
        "text": "some claim",
        "claimReview": [
            {
                "publisher": {"name": "Test Org", "site": "test.org"},
                "url": "https://test.org/review",
                "textualRating": rating,
            }
        ],
    }


def _derive_from_ratings(ratings: list[str]) -> CredibilityScore:
    """Convert a flat list of rating strings to a score via derive_score."""
    claims = [_make_claim(r) for r in ratings]
    score, _ = derive_score(claims)
    return score


# ---------------------------------------------------------------------------
# Property 4: Scoring reflects majority rating
# Feature: fake-information-tracker, Property 4: scoring reflects majority rating
# ---------------------------------------------------------------------------

@given(
    ratings=st.lists(st.sampled_from(ALL_KNOWN_RATINGS), min_size=1)
)
@hyp_settings(max_examples=200)
def test_scoring_reflects_majority_rating(ratings: list[str]) -> None:
    """For any non-empty list of known ratings, the majority-vote rule holds."""
    # Feature: fake-information-tracker, Property 4: scoring reflects majority rating
    score = _derive_from_ratings(ratings)

    pos = sum(1 for r in ratings if classify_rating(r) == CredibilityScore.high)
    neg = sum(1 for r in ratings if classify_rating(r) == CredibilityScore.low)

    if pos > neg:
        assert score == CredibilityScore.high, (
            f"Expected high (pos={pos}, neg={neg}), got {score}. ratings={ratings}"
        )
    elif neg > pos:
        assert score == CredibilityScore.low, (
            f"Expected low (pos={pos}, neg={neg}), got {score}. ratings={ratings}"
        )
    else:
        assert score == CredibilityScore.mixed, (
            f"Expected mixed (pos={pos}, neg={neg}), got {score}. ratings={ratings}"
        )


# ---------------------------------------------------------------------------
# Property 5: Rating normalization is case-insensitive
# Feature: fake-information-tracker, Property 5: rating normalization is case-insensitive
# ---------------------------------------------------------------------------

@given(
    rating=st.sampled_from(ALL_KNOWN_RATINGS),
    case_fn=st.sampled_from([str.upper, str.lower, str.title]),
)
@hyp_settings(max_examples=100)
def test_rating_normalization_is_case_insensitive(
    rating: str, case_fn
) -> None:
    """Arbitrary casing of a known rating must yield the same CredibilityScore."""
    # Feature: fake-information-tracker, Property 5: rating normalization is case-insensitive
    assert classify_rating(rating) == classify_rating(case_fn(rating)), (
        f"classify_rating({rating!r}) != classify_rating({case_fn(rating)!r})"
    )


# ---------------------------------------------------------------------------
# Unit tests for derive_score
# ---------------------------------------------------------------------------

def test_derive_score_empty_claims_returns_mixed() -> None:
    score, entries = derive_score([])
    assert score == CredibilityScore.mixed
    assert entries == []


def test_derive_score_all_positive_returns_high() -> None:
    claims = [_make_claim("True"), _make_claim("Correct"), _make_claim("Accurate")]
    score, entries = derive_score(claims)
    assert score == CredibilityScore.high
    assert len(entries) <= 3


def test_derive_score_all_negative_returns_low() -> None:
    claims = [_make_claim("False"), _make_claim("Misleading"), _make_claim("Fake")]
    score, entries = derive_score(claims)
    assert score == CredibilityScore.low


def test_derive_score_tie_returns_mixed() -> None:
    claims = [_make_claim("True"), _make_claim("False")]
    score, _ = derive_score(claims)
    assert score == CredibilityScore.mixed


def test_derive_score_unknown_rating_returns_mixed() -> None:
    claims = [_make_claim("Needs Context"), _make_claim("Satire")]
    score, entries = derive_score(claims)
    assert score == CredibilityScore.mixed
    # Ratings that don't match any keyword should still appear in entries
    assert any(e.rating in ("Needs Context", "Satire") for e in entries)


def test_derive_score_caps_entries_at_three() -> None:
    """Even with many claims, at most 3 entries should be returned."""
    claims = [_make_claim("True")] * 10
    _, entries = derive_score(claims)
    assert len(entries) == 3


def test_derive_score_missing_publisher_name_uses_fallback() -> None:
    claim = {
        "claimReview": [
            {"publisher": {}, "url": None, "textualRating": "True"}
        ]
    }
    _, entries = derive_score([claim])
    assert entries[0].organization == "Unknown Organization"


def test_derive_score_missing_rating_uses_fallback() -> None:
    claim = {
        "claimReview": [
            {"publisher": {"name": "Org"}, "url": None, "textualRating": ""}
        ]
    }
    _, entries = derive_score([claim])
    assert entries[0].rating == "No rating available"


def test_derive_score_url_is_none_when_absent() -> None:
    claim = {
        "claimReview": [
            {"publisher": {"name": "Org"}, "textualRating": "True"}
        ]
    }
    _, entries = derive_score([claim])
    assert entries[0].url is None


def test_classify_rating_pants_on_fire_is_low() -> None:
    assert classify_rating("Pants on Fire") == CredibilityScore.low


def test_classify_rating_mostly_true_is_high() -> None:
    assert classify_rating("Mostly True") == CredibilityScore.high


def test_classify_rating_mostly_false_is_low() -> None:
    assert classify_rating("Mostly False") == CredibilityScore.low


def test_classify_rating_unknown_is_mixed() -> None:
    assert classify_rating("Needs More Context") == CredibilityScore.mixed


def test_classify_rating_strips_whitespace() -> None:
    assert classify_rating("  True  ") == CredibilityScore.high
