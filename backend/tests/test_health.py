"""Tests the public health endpoint and OpenAPI contract."""

import pathlib

from fastapi import routing
from fastapi import testclient
import pydantic
import pytest
import yaml

from app import api_models
from app import main

CONTRACT = pathlib.Path(__file__).resolve().parents[2] / "openapi.yaml"


def test_health_returns_ok(tmp_path: pathlib.Path) -> None:
    """Checks the status code and response consumed by the frontend."""
    with testclient.TestClient(main.create_app(tmp_path)) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    payload: object = response.json()
    assert payload == {"status": "ok"}


def test_published_openapi_matches_contract(tmp_path: pathlib.Path) -> None:
    """Checks the API-generated schema against the authoritative YAML."""
    with testclient.TestClient(main.create_app(tmp_path)) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    published: object = response.json()
    expected: object = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    assert published == expected


def test_registered_routes_match_contract() -> None:
    """Checks registered routes, including those excluded from OpenAPI."""
    contract: object = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    assert isinstance(contract, dict)
    paths: object = contract.get("paths")
    assert isinstance(paths, dict)
    http_methods = {
        "get",
        "put",
        "post",
        "delete",
        "options",
        "head",
        "patch",
        "trace",
    }
    expected: list[tuple[str, str]] = []
    for path, item in paths.items():
        assert isinstance(path, str) and isinstance(item, dict)
        for method in item:
            assert isinstance(method, str)
            if method in http_methods:
                expected.append((path, method.upper()))

    actual: list[tuple[str, str]] = []
    for route in routing.iter_route_contexts(main.app.routes):
        # FastAPI documentation routes are Starlette routes, not APIRoutes.
        if isinstance(route.original_route, routing.APIRoute):
            assert route.methods is not None
            assert route.path_format is not None
            actual.extend(
                (route.path_format, method) for method in route.methods
            )
    assert sorted(actual) == sorted(expected)


def test_docs_are_available(tmp_path: pathlib.Path) -> None:
    """Checks that Swagger UI loads and references the published schema."""
    with testclient.TestClient(main.create_app(tmp_path)) as client:
        response = client.get("/docs")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "SwaggerUIBundle" in response.text
    assert "/openapi.json" in response.text


@pytest.mark.parametrize("payload", [{}, {"status": "unknown"}, {"status": 1}])
def test_health_model_rejects_invalid_payload(payload: object) -> None:
    """Checks runtime validation of the generated contract model."""
    with pytest.raises(pydantic.ValidationError):
        api_models.HealthResponse.model_validate(payload)
