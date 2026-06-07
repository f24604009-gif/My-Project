"""
FastAPI route handlers for the Fake Information Tracker API.

Endpoints:
  POST /check/claim  — fact-check a text claim
  POST /check/url    — fact-check a URL by its domain
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from config import settings
from models.schemas import ClaimRequest, FactCheckResult, URLRequest
from services import fact_check_service
from services.exceptions import APITimeoutError, ExternalServiceError

router = APIRouter()


def get_api_key() -> str:
    """Return the Google Fact Check API key or raise HTTP 500 if unset."""
    key = settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value()
    if not key:
        raise HTTPException(
            status_code=500,
            detail="Server configuration error. Contact the administrator.",
        )
    return key


@router.post("/check/claim", response_model=FactCheckResult)
async def check_claim(body: ClaimRequest) -> FactCheckResult:
    """Fact-check a text claim.

    - 200: FactCheckResult
    - 422: validation error (empty / too-long claim)
    - 500: API key not configured
    - 502: external fact-check service unavailable
    - 504: external fact-check service timed out
    """
    api_key = get_api_key()
    try:
        return await fact_check_service.check_claim(body.claim, api_key)
    except APITimeoutError:
        raise HTTPException(
            status_code=504,
            detail="The fact-check service timed out. Please try again.",
        )
    except ExternalServiceError:
        raise HTTPException(
            status_code=502,
            detail="External fact-check service is unavailable.",
        )


@router.post("/check/url", response_model=FactCheckResult)
async def check_url(body: URLRequest) -> FactCheckResult:
    """Fact-check a URL by querying its domain.

    - 200: FactCheckResult
    - 422: validation error (invalid URL)
    - 500: API key not configured
    - 502: external fact-check service unavailable
    - 504: external fact-check service timed out
    """
    api_key = get_api_key()
    try:
        return await fact_check_service.check_url(body.url, api_key)
    except APITimeoutError:
        raise HTTPException(
            status_code=504,
            detail="The fact-check service timed out. Please try again.",
        )
    except ExternalServiceError:
        raise HTTPException(
            status_code=502,
            detail="External fact-check service is unavailable.",
        )
