"""Defines the Documents Generator HTTP API."""

from typing import Literal, TypedDict

import fastapi

# Uvicorn loads app.main:app. Register routes here and keep request state local.
app = fastapi.FastAPI(title="Documents Generator API")


class HealthResponse(TypedDict):
    """Describes the payload returned by the health endpoint.

    Attributes:
        status: Always "ok" for a successful health check.
    """

    status: Literal["ok"]


# Keep the published OpenAPI schema while checking the exact keys with mypy.
@app.get("/api/health", response_model=dict[str, Literal["ok"]])
async def health() -> HealthResponse:
    """Returns the API health status."""
    return {"status": "ok"}
