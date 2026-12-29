"""Tests the security and caching headers of every answer."""

from collections.abc import Iterator
import pathlib

import apps
import builds
import fastapi
from fastapi import responses
from fastapi import testclient
import pytest

from app import main

SECURITY_HEADERS = {
    "content-security-policy": (
        "default-src 'none'; script-src 'self'; "
        "style-src 'self' "
        "'sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU='; "
        "connect-src 'self'; img-src 'self'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'"
    ),
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
}
YEAR = "public, max-age=31536000, immutable"
API_PAGES = ("/docs", "/redoc", "/docs/oauth2-redirect")


def _fail() -> None:
    raise ValueError("unexpected")


def _fail_midway() -> responses.StreamingResponse:
    def body() -> Iterator[str]:
        yield "start"
        _fail()

    return responses.StreamingResponse(body())


def _own_caching() -> fastapi.Response:
    return fastapi.Response(headers={"cache-control": "private, max-age=5"})


@pytest.fixture(name="page_client")
def _page_client(
    build_directory: pathlib.Path,
) -> Iterator[testclient.TestClient]:
    application = main.create_app(build_directory)
    application.add_api_route("/api/fail", _fail)
    application.add_api_route("/api/own-caching", _own_caching)
    with testclient.TestClient(
        application,
        base_url="http://localhost",
        raise_server_exceptions=False,
    ) as client:
        yield client


def _assert_headers(headers: dict[str, str], caching: str) -> None:
    expected = SECURITY_HEADERS | {"cache-control": caching}
    assert {name: headers.get(name) for name in expected} == expected


@pytest.mark.parametrize(
    ("method", "path", "status", "caching"),
    [
        ("GET", "/", 200, "no-cache"),
        ("GET", "/index.html", 200, "no-cache"),
        ("GET", "/assets/app.js", 200, YEAR),
        ("HEAD", "/assets/app.js", 200, YEAR),
        ("GET", "/assets/gone.js", 404, "no-store"),
        ("GET", "/assets/..%2Findex.html", 404, "no-store"),
        ("GET", "/assets%2F..%2Findex.html", 404, "no-store"),
        ("GET", "/nope", 404, "no-store"),
        ("POST", "/", 405, "no-store"),
        ("GET", "/api/health", 200, "no-store"),
        ("GET", "/api/nope", 404, "no-store"),
        ("PUT", "/api/health", 405, "no-store"),
        ("GET", "/api/fail", 500, "no-store"),
        ("GET", "/api/own-caching", 200, "private, max-age=5"),
    ],
)
def test_every_kind_of_path(
    page_client: testclient.TestClient,
    method: str,
    path: str,
    status: int,
    caching: str,
) -> None:
    """Checks the headers of the page, its files, the API and errors."""
    response = page_client.request(method, path)

    assert response.status_code == status
    _assert_headers(dict(response.headers), caching)


@pytest.mark.parametrize(
    "path", ["/templates/id", "/recycle-bin", "/nope", "/%2e%2e/secret.txt"]
)
def test_page_addresses(page_client: testclient.TestClient, path: str) -> None:
    """Checks that only a request for HTML gets the app."""
    response = page_client.get(path, headers={"accept": "text/html"})

    assert response.status_code == 200
    assert response.text == builds.PAGE
    _assert_headers(dict(response.headers), "no-cache")
    assert page_client.get(path).status_code == 404


@pytest.mark.parametrize(
    ("path", "caching"), [("/", "no-cache"), ("/assets/app.js", YEAR)]
)
def test_unchanged_files_keep_their_caching(
    page_client: testclient.TestClient, path: str, caching: str
) -> None:
    """Checks the answer to a browser that already has the file."""
    tag = page_client.get(path).headers["etag"]

    response = page_client.get(path, headers={"if-none-match": tag})

    assert response.status_code == 304
    _assert_headers(dict(response.headers), caching)


def test_part_of_a_file_keeps_its_caching(
    page_client: testclient.TestClient,
) -> None:
    """Checks the answer to a browser that asks for some of a file."""
    response = page_client.get("/assets/app.js", headers={"range": "bytes=0-3"})

    assert response.status_code == 206
    _assert_headers(dict(response.headers), YEAR)


@pytest.mark.parametrize("path", [*API_PAGES, "/openapi.json"])
def test_the_app_with_a_page_has_no_api_pages(
    page_client: testclient.TestClient, path: str
) -> None:
    """Checks that only the description of the API is left, under the policy."""
    response = page_client.get(path)

    if path in API_PAGES:
        assert response.status_code == 404
        _assert_headers(dict(response.headers), "no-store")
    else:
        assert response.status_code == 200
        _assert_headers(dict(response.headers), "no-cache")


@pytest.mark.parametrize("path", API_PAGES)
def test_api_pages_work_without_a_page(
    client: testclient.TestClient, path: str
) -> None:
    """Checks that only the policy, which would blank them, is left off."""
    response = client.get(path)

    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
    expected = SECURITY_HEADERS | {"cache-control": "no-cache"}
    del expected["content-security-policy"]
    assert {name: response.headers.get(name) for name in expected} == expected


@pytest.mark.parametrize("path", ["/openapi.json", "/docs/"])
def test_the_policy_is_left_off_no_other_path(
    client: testclient.TestClient, path: str
) -> None:
    """Checks paths beside the API pages."""
    response = client.get(path, follow_redirects=False)

    assert (
        response.headers["content-security-policy"]
        == SECURITY_HEADERS["content-security-policy"]
    )


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"content-type": "text/plain"}, 415),
        ({"origin": "http://elsewhere.example"}, 403),
    ],
)
def test_refused_uploads(
    data_directory: pathlib.Path, headers: dict[str, str], status: int
) -> None:
    """Checks the headers of an upload that is turned away."""
    with testclient.TestClient(
        apps.create(data_directory), base_url="http://localhost"
    ) as client:
        response = client.post(
            "/api/templates",
            params={"filename": "a.docx"},
            headers=headers,
            content=b"text",
        )

    assert response.status_code == status
    _assert_headers(dict(response.headers), "no-store")


def test_unexpected_errors_still_reach_the_server(
    build_directory: pathlib.Path,
) -> None:
    """Checks that answering with headers does not hide the error."""
    application = main.create_app(build_directory)
    application.add_api_route("/api/fail", _fail)
    client = testclient.TestClient(application, base_url="http://localhost")

    with client, pytest.raises(ValueError, match="unexpected"):
        client.get("/api/fail")


def test_a_failure_midway_is_not_answered_twice(
    build_directory: pathlib.Path,
) -> None:
    """Checks that a started answer is cut off with the error that caused it."""
    application = main.create_app(build_directory)
    application.add_api_route("/api/fail-midway", _fail_midway)
    client = testclient.TestClient(application, base_url="http://localhost")

    with client, pytest.raises(ValueError, match="unexpected"):
        client.get("/api/fail-midway")
