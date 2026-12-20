"""Defines the Documents Generator HTTP API."""

import typing

import fastapi

app = fastapi.FastAPI(title="Documents Generator API")


@app.get("/api/health")
async def health() -> dict[str, typing.Literal["ok"]]:
    """Returns the API health status."""
    return {"status": "ok"}
