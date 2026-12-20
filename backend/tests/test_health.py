"""Tests the public health endpoint."""

from fastapi import testclient

from app import main


def test_health_returns_ok() -> None:
    """Checks the status code and response consumed by the frontend."""
    with testclient.TestClient(main.app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload: object = response.json()
    assert payload == {"status": "ok"}
