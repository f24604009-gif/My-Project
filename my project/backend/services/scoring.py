"""
Credibility score derivation from Google Fact Check API claim data.

Implements majority-vote logic over textualRating fields, with
case-insensitive keyword matching.
"""

from __future__ import annotations

from models.schemas import CredibilityScore, ExplanationEntry

# ---------------------------------------------------------------------------
# Keyword sets — negative checked first to avoid "mostly true" matching "true"
# before "mostly false" can match "false".
# ---------------------------------------------------------------------------

POSITIVE_KEYWORDS: frozenset[str] = frozenset(
    {
        "true",
        "correct",
        "accurate",
        "verified",
        "confirmed",
        "mostly true",
    }
)

NEGATIVE_KEYWORDS: frozenset[str] = frozenset(
    {
        "false",
        "incorrect",
        "misleading",
        "pants on fire",
        "fabricated",
        "fake",
        "inaccurate",
        "wrong",
        "mostly false",
    }
)


def classify_rating(textual_rating: str) -> CredibilityScore:
    """Map a single free-form textualRating string to a CredibilityScore bucket.

    Normalization:
    - Strip leading/trailing whitespace.
    - Convert to lowercase.
    - Substring-match against NEGATIVE_KEYWORDS first, then POSITIVE_KEYWORDS.
    - Unrecognised ratings fall through to `mixed`.
    """
    normalized = textual_rating.strip().lower()

    # Negative keywords checked first (they tend to be more specific,
    # e.g. "mostly false" contains "false" — checking negative first ensures
    # we don't accidentally match the positive keyword "true" inside "untrue").
    for kw in NEGATIVE_KEYWORDS:
        if kw in normalized:
            return CredibilityScore.low

    for kw in POSITIVE_KEYWORDS:
        if kw in normalized:
            return CredibilityScore.high

    return CredibilityScore.mixed


def derive_score(
    claims: list[dict],
) -> tuple[CredibilityScore, list[ExplanationEntry]]:
    """Derive a CredibilityScore and up to 3 ExplanationEntry items from claims.

    Majority-vote rule:
    - Count positive vs. negative individual ClaimReview ratings.
    - >50% positive  → high
    - >50% negative  → low
    - tie / all-mixed / empty → mixed

    Args:
        claims: Raw list of Claim dicts returned by the Google Fact Check API.

    Returns:
        A (CredibilityScore, list[ExplanationEntry]) tuple. The entries list
        contains at most 3 items taken from the first ClaimReview objects.
    """
    if not claims:
        return CredibilityScore.mixed, []

    positive_count = 0
    negative_count = 0
    entries: list[ExplanationEntry] = []

    for claim in claims:
        for review in claim.get("claimReview", []):
            rating_text: str = review.get("textualRating", "") or ""
            bucket = classify_rating(rating_text)

            if bucket == CredibilityScore.high:
                positive_count += 1
            elif bucket == CredibilityScore.low:
                negative_count += 1

            if len(entries) < 3:
                publisher = review.get("publisher") or {}
                org_name: str = publisher.get("name", "") or "Unknown Organization"
                if not org_name.strip():
                    org_name = "Unknown Organization"

                rating_label: str = rating_text.strip() or "No rating available"

                review_url: str | None = review.get("url") or None

                entries.append(
                    ExplanationEntry(
                        organization=org_name,
                        rating=rating_label,
                        url=review_url,
                    )
                )

    total = positive_count + negative_count
    if total == 0:
        score = CredibilityScore.mixed
    elif positive_count > negative_count:
        score = CredibilityScore.high
    elif negative_count > positive_count:
        score = CredibilityScore.low
    else:
        # Exact tie
        score = CredibilityScore.mixed

    return score, entries
