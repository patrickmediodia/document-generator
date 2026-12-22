"""Defines the Documents Generator HTTP API."""

import fastapi

from app import api_models

# Uvicorn loads app.main:app. Register routes here and keep request state local.
app = fastapi.FastAPI(title="Documents Generator API")


@app.get("/api/health")
async def health() -> api_models.HealthResponse:
    """Returns the API health status."""
    return api_models.HealthResponse(status="ok")
