"""Tests making a document over HTTP, with real processes."""

import pathlib
import sys
import uuid

import apps
import documents
import fastapi
from fastapi import testclient
import filled
import httpx2
import pytest

from app.processing import checking
from app.processing import document_maker
from app.processing import work_queue
from app.web import dependencies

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


def _without_room(
    application: fastapi.FastAPI, *, at_once: int = 1, places: int = 1
) -> None:
    queue = work_queue.WorkQueue(
        at_once=at_once,
        places=places,
        wait_seconds=0.1,
        busy=document_maker.BUSY,
    )
    overrides = application.dependency_overrides
    overrides[dependencies.get_document_queue] = lambda: queue


def test_is_busy_when_no_place_is_free(data_directory: pathlib.Path) -> None:
    """Checks the 503 response."""
    application = apps.create(data_directory)
    _without_room(application, places=0)

    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        response = _fill(client, _upload(client), {})

    assert response.status_code == 503


PROBES = pathlib.Path(__file__).resolve().parents[1] / "helpers/word/probes.py"
_CRASHES = (sys.executable, "-B", str(PROBES), "crash")
_MISSING = ("/nonexistent/program",)


@pytest.mark.parametrize(
    ("limit", "programs"),
    [
        ("places", None),
        ("at_once", None),
        ("", checking.DocumentPrograms(check_command=_CRASHES, seconds=30)),
        ("", checking.DocumentPrograms(check_command=_MISSING)),
        ("", checking.DocumentPrograms(fill_command=_CRASHES, seconds=30)),
        ("", checking.DocumentPrograms(fill_command=_MISSING)),
    ],
    ids=[
        "no-place",
        "no-turn",
        "finding-fails",
        "finding-cannot-start",
        "filling-fails",
        "filling-cannot-start",
    ],
)
def test_speaks_of_filling_when_it_cannot_fill(
    data_directory: pathlib.Path,
    limit: str,
    programs: checking.DocumentPrograms | None,
) -> None:
    """Checks that no refusal tells of a check, which the person never asked."""
    with testclient.TestClient(
        apps.create(data_directory), base_url="http://localhost"
    ) as client:
        identifier = _upload(client)
    application = apps.create(data_directory)
    if limit == "places":
        _without_room(application, places=0)
    elif limit == "at_once":
        _without_room(application, at_once=0)
    if programs is not None:
        application.dependency_overrides[dependencies.get_document_programs] = (
            lambda: programs
        )

    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        response = _fill(client, identifier, {})

    payload: object = response.json()
    assert isinstance(payload, dict)
    message = str(payload["message"])
    assert payload["code"] in ("server_busy", "check_failed")
    assert "check" not in message.lower()
    assert "then upload that file" not in message


def test_leaves_the_template_as_it_was(client: testclient.TestClient) -> None:
    """Checks that a second filling starts from the upload."""
    identifier = _upload(client)

    first = _fill(client, identifier, {"name:name": "a"})
    second = _fill(client, identifier, {"name:name": "a"})

    assert first.content == second.content


@pytest.mark.parametrize("number", [1, 0, 1.0, 1.5, 2])
def test_refuses_a_number_as_an_answer(
    client: testclient.TestClient, number: float
) -> None:
    """Checks that only text, true and false are answers, as published."""
    response = _fill(client, _upload(client), {"name:ok": number})

    assert response.status_code == 422, response.text
    payload: object = response.json()
    assert isinstance(payload, dict)
    assert payload["code"] == "invalid_request"
