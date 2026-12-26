"""Tests which hosts and websites may use the templates."""

import pathlib

import asgi
import documents
from fastapi import testclient
import pytest

LETTER = documents.docx(documents.paragraph("{{a}}"))
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ABSENT = "/api/templates/00000000-0000-4000-8000-000000000000"
ABSENT_DELETED = "/api/recycle-bin/00000000-0000-4000-8000-000000000000"


def _statuses(
    client: testclient.TestClient, headers: dict[str, str]
) -> tuple[int, ...]:
    """Calls list, upload, get and delete, and those of the recycle bin.

    Returns:
        Their status codes.
    """
    return (
        client.get("/api/templates", headers=headers).status_code,
        client.post(
            "/api/templates?filename=a.docx",
            content=LETTER,
            headers={"content-type": DOCX, **headers},
        ).status_code,
        client.get(ABSENT, headers=headers).status_code,
        client.delete(ABSENT, headers=headers).status_code,
        client.get("/api/recycle-bin", headers=headers).status_code,
        client.post(f"{ABSENT_DELETED}/restore", headers=headers).status_code,
        client.delete(ABSENT_DELETED, headers=headers).status_code,
    )


ALLOWED = (200, 201, 404, 404, 200, 404, 404)
REFUSED = (403, 403, 403, 403, 403, 403, 403)
READ_ONLY = (200, 403, 404, 403, 200, 403, 403)


@pytest.mark.parametrize(
    ("headers", "statuses"),
    [
        ({"host": "localhost:5173"}, ALLOWED),
        ({"host": "127.0.0.1"}, ALLOWED),
        ({"host": "[::1]:8000"}, ALLOWED),
        ({"host": "LOCALHOST:8000"}, ALLOWED),
        ({"host": "example.com"}, REFUSED),
        ({"host": "localhost.example.com"}, REFUSED),
        ({"host": "127.0.0.1.example.com:8000"}, REFUSED),
        ({"host": "example.com@localhost"}, REFUSED),
        ({"host": ""}, REFUSED),
        ({"sec-fetch-site": "same-origin"}, ALLOWED),
        # The development server changes Host but not Origin.
        (
            {
                "sec-fetch-site": "same-origin",
                "origin": "http://localhost:5173",
                "host": "127.0.0.1:8000",
            },
            ALLOWED,
        ),
        ({"sec-fetch-site": "same-site"}, READ_ONLY),
        ({"sec-fetch-site": "cross-site"}, READ_ONLY),
        ({"sec-fetch-site": "none"}, READ_ONLY),
        (
            {"sec-fetch-site": "cross-site", "origin": "http://localhost"},
            READ_ONLY,
        ),
        ({"origin": "http://localhost"}, ALLOWED),
        ({"origin": "http://localhost:9999"}, READ_ONLY),
        ({"origin": "http://example.com"}, READ_ONLY),
        ({"origin": "null"}, READ_ONLY),
    ],
)
def test_checks_the_host_and_the_origin(
    client: testclient.TestClient,
    headers: dict[str, str],
    statuses: tuple[int, ...],
) -> None:
    """Checks each header combination on every operation."""
    assert _statuses(client, headers) == statuses


def test_refusals_use_the_error_body(client: testclient.TestClient) -> None:
    """Checks the 403 body."""
    response = client.get("/api/templates", headers={"host": "example.com"})

    payload: object = response.json()
    assert isinstance(payload, dict)
    assert payload["code"] == "request_not_allowed"
    assert "example.com" not in str(payload["message"])


def test_health_has_no_host_check(client: testclient.TestClient) -> None:
    """Checks that the health operation is unchanged."""
    response = client.get("/api/health", headers={"host": "example.com"})

    assert response.status_code == 200


def test_refuses_another_origin_before_reading_the_body(
    tmp_path: pathlib.Path,
) -> None:
    """Checks that nothing is read from a refused upload."""
    status, _, read = asgi.upload(
        tmp_path,
        {
            "host": "localhost",
            "content-type": DOCX,
            "sec-fetch-site": "cross-site",
        },
        asgi.chunks(b"x", limit=0),
    )

    assert (status, read) == (403, 0)
