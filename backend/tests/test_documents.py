"""Tests making a document over HTTP, with real processes."""

import uuid

import documents
from fastapi import testclient
import filled
import httpx2
import pytest

from app import upload_queue

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
LETTER = documents.docx(
    documents.paragraph("Dear {{name}},")
    + "<w:p>"
    + documents.control(documents.DATE, tag="day")
    + "</w:p>"
    + "<w:p>"
    + documents.control(documents.CHECKBOX, tag="ok")
    + "</w:p>"
)


def _upload(client: testclient.TestClient, content: bytes = LETTER) -> str:
    response = client.post(
        "/api/templates?filename=letter.docx",
        content=content,
        headers={"content-type": DOCX},
    )
    assert response.status_code == 201, response.text
    payload: object = response.json()
    assert isinstance(payload, dict)
    return str(payload["id"])


def _fill(
    client: testclient.TestClient, identifier: str, answers: object
) -> httpx2.Response:
    return client.post(
        f"/api/templates/{identifier}/documents", json={"answers": answers}
    )


def test_returns_the_filled_document(client: testclient.TestClient) -> None:
    """Checks the body and headers of a success."""
    identifier = _upload(client)
    answers = {
        "name:name": "Ann\nLee",
        "name:day": "2026-04-04",
        "name:ok": True,
    }

    response = _fill(client, identifier, answers)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == DOCX
    assert response.headers.get_list("cache-control") == ["no-store"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in response.headers
    assert filled.paragraphs(filled.part(response.content)) == [
        "Dear Ann\nLee,",
        "4 April 2026",
        "\u2612",
    ]


def test_the_filled_document_can_be_uploaded_again(
    client: testclient.TestClient,
) -> None:
    """Checks that the result passes the upload checks."""
    response = _fill(client, _upload(client), {})

    assert _upload(client, response.content)


@pytest.mark.parametrize(
    ("answers", "status", "code"),
    [
        ({"secret": "x"}, 422, "invalid_answers"),
        ({"name:ok": "secret"}, 422, "invalid_answers"),
        ({"name:name": True}, 422, "invalid_answers"),
        ({"name:day": "2026-02-30"}, 422, "invalid_answers"),
        ({"name:name": "secret" + "x" * 9_995}, 413, "answers_too_large"),
    ],
    ids=["unknown", "checkbox", "text", "date", "too-long"],
)
def test_refuses_answers(
    client: testclient.TestClient,
    answers: dict[str, object],
    status: int,
    code: str,
) -> None:
    """Checks the codes of answers that the fields cannot take."""
    response = _fill(client, _upload(client), answers)

    payload: object = response.json()
    assert isinstance(payload, dict)
    assert (response.status_code, payload["code"]) == (status, code)
    assert response.headers.get_list("cache-control") == ["no-store"]
    assert "content-security-policy" in response.headers
    assert "secret" not in str(payload["message"])


def test_refuses_answers_that_add_too_much(
    client: testclient.TestClient,
) -> None:
    """Checks a repeated field."""
    content = documents.docx(documents.paragraph("{{a}}") * 501)

    response = _fill(client, _upload(client, content), {"name:a": "x" * 10_000})

    assert response.status_code == 413


def test_does_not_know_other_templates(client: testclient.TestClient) -> None:
    """Checks the 404 response."""
    response = _fill(client, str(uuid.uuid4()), {})

    assert response.status_code == 404


def test_is_busy_when_no_place_is_free(
    client: testclient.TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks the 503 response."""
    identifier = _upload(client)
    monkeypatch.setattr(upload_queue, "PLACES", 0)

    response = _fill(client, identifier, {})

    assert response.status_code == 503


def test_leaves_the_template_as_it_was(client: testclient.TestClient) -> None:
    """Checks that a second filling starts from the upload."""
    identifier = _upload(client)

    first = _fill(client, identifier, {"name:name": "a"})
    second = _fill(client, identifier, {"name:name": "a"})

    assert first.content == second.content
