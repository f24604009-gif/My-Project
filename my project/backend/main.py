"""
Fake Information Tracker — FastAPI application entry point.

Run with:
    cd backend
    uvicorn main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from api.routes import router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler.

    Validates critical configuration on startup and logs warnings/errors
    so operators know immediately if the service will not work correctly.
    """
    key = settings.GOOGLE_FACT_CHECK_API_KEY.get_secret_value()
    if not key:
        logger.critical(
            "GOOGLE_FACT_CHECK_API_KEY is not set. "
            "Fact-check endpoints will return HTTP 500 until it is configured."
        )
    yield
    # Shutdown logic (none required for now) would go here.


app = FastAPI(
    title="Fake Information Tracker",
    description="Proxy API for the Google Fact Check Tools API.",
    version="1.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — Hackathon Bypass (Modified for Local File Connections)
# Allow all origins so frontend file can connect directly without any block.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows any origin (file://, http://127.0.0.1, etc.)
    allow_credentials=True,
    allow_methods=["*"],  # Allows GET, POST, OPTIONS, etc.
    allow_headers=["*"],  # Allows Content-Type and other headers
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(router)