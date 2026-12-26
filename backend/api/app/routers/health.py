"""Defines the health operation."""

import fastapi

from app import api_models

router = fastapi.APIRouter()


@router.get("/api/health")
async def health() -> api_models.HealthResponse:
    """Returns the API health status."""
    return api_models.HealthResponse(status="ok")
