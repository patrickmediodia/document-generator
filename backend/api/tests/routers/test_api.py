"""Tests the template operations over HTTP."""

import datetime
import hashlib
import pathlib
import uuid
import zipfile

import apps
import documents
from fastapi import testclient
import httpx2
import pytest

LETTER = documents.docx(documents.paragraph("Dear {{client_name}},"))
TEXT_FIELD = {
    "id": "name:client name",
    "type": "text",
    "label": "Client name",
    "occurrences": 1,
    "start": "",
}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOTX = "application/vnd.openxmlformats-officedocument.wordprocessingml.template"


def _upload(
    client: testclient.TestClient,
    content: bytes = LETTER,
    filename: str = "Letter.docx",
    content_type: str = DOCX,
) -> httpx2.Response:
    return client.post(
        "/api/templates",
        params={"filename": filename},
        content=content,
        headers={"content-type": content_type},
    )


def _object(response: httpx2.Response) -> dict[str, object]:
    payload: object = response.json()
    assert isinstance(payload, dict)
    return {str(key): value for key, value in payload.items()}


def _names(client: testclient.TestClient) -> list[str]:
    templates = _object(client.get("/api/templates"))["templates"]
    assert isinstance(templates, list)
    return [template["name"] for template in templates]


def test_uploads_then_lists_gets_and_deletes(
    client: testclient.TestClient,
) -> None:
    """Checks the four operations on one template."""
    created = _upload(client)

    assert created.status_code == 201
    template = _object(created)
    identifier = str(template["id"])
    assert uuid.UUID(identifier)
    assert template == {
        "id": identifier,
        "name": "Letter",
        "uploaded_at": template["uploaded_at"],
        "sha256": hashlib.sha256(LETTER).hexdigest(),
        "fields": [TEXT_FIELD],
        "notices": [],
        "may_delete": True,
        "uploaded_by": None,
    }
    assert _object(client.get(f"/api/templates/{identifier}")) == template
    assert _object(client.get("/api/templates")) == {
        "templates": [
            {
                "id": identifier,
                "name": "Letter",
                "uploaded_at": template["uploaded_at"],
                "sha256": template["sha256"],
                "field_count": 1,
                "may_delete": True,
                "uploaded_by": None,
            }
        ]
    }

    deleted = client.delete(f"/api/templates/{identifier}")

    assert (deleted.status_code, deleted.content) == (204, b"")
    assert client.get(f"/api/templates/{identifier}").status_code == 404
    assert not _names(client)


@pytest.mark.parametrize(
    ("filename", "name"),
    [
        ("Letter.DOTX", "Letter"),
        ("C:\\Users\\me\\Offer v2.docx", "Offer v2"),
        ("../../etc/Offer.docx", "Offer"),
        ("Off\ner\x7f.docx", "Offer"),
        ("report.final", "report.final"),
        (" .docx", "Untitled template"),
        ("folder/", "Untitled template"),
    ],
)
def test_names_templates_after_the_file(
    client: testclient.TestClient, filename: str, name: str
) -> None:
    """Checks that names lose folders, control characters and extensions."""
    assert _object(_upload(client, filename=filename))["name"] == name


def test_lists_newest_first_and_numbers_repeated_names(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the order follows the upload time."""
    times = iter(
        datetime.datetime(2026, 1, day, tzinfo=datetime.UTC)
        for day in (2, 3, 1)
    )
    application = apps.create(data_directory, clock=lambda: next(times))
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        for number in range(3):
            content = documents.docx(documents.paragraph("{{a}}", str(number)))
            assert _upload(client, content).status_code == 201
        listed = _object(client.get("/api/templates"))["templates"]

    assert isinstance(listed, list)
    assert [item["uploaded_at"][:10] for item in listed] == [
        "2026-01-03",
        "2026-01-02",
        "2026-01-01",
    ]
    assert len({item["id"] for item in listed}) == 3
    assert [item["name"] for item in listed] == [
        "Letter (2)",
        "Letter",
        "Letter (3)",
    ]


def _assert_error(response: httpx2.Response, status: int, code: str) -> str:
    assert response.status_code == status
    payload = _object(response)
    assert set(payload) == {"code", "message"}
    assert payload["code"] == code
    message = payload["message"]
    assert isinstance(message, str) and message
    return message


@pytest.mark.parametrize(
    ("content", "status", "code"),
    [
        (b"secret-bytes", 422, "not_word_document"),
        (LETTER[:200], 422, "damaged_file"),
        (documents.docx(), 422, "no_fields"),
        (
            documents.docx(parts={"word/vbaProject.bin": b""}),
            422,
            "contains_macros",
        ),
        (
            documents.docx('<w:p><w:fldSimple w:instr="DDE a"/></w:p>'),
            422,
            "unsafe_content",
        ),
        (
            documents.docx(parts={"word/media/a.bin": bytes(101 << 20)}),
            422,
            "contents_too_large",
        ),
        (
            documents.docx(
                documents.paragraph("{{a}}")
                + documents.control(documents.DATE, tag="a")
            ),
            422,
            "field_conflict",
        ),
        (bytes(10 * 1024 * 1024 + 1), 413, "file_too_large"),
    ],
    ids=[
        "not-word",
        "damaged",
        "no-fields",
        "macros",
        "unsafe",
        "too-large-inside",
        "conflict",
        "too-large",
    ],
)
def test_refused_uploads_have_a_code_and_store_nothing(
    client: testclient.TestClient, content: bytes, status: int, code: str
) -> None:
    """Checks the error body of each refused document."""
    _assert_error(_upload(client, content), status, code)

    assert not _names(client)


def test_accepts_an_upload_of_exactly_ten_megabytes(
    client: testclient.TestClient,
) -> None:
    """Checks that the size limit is inclusive."""
    content = documents.docx(
        documents.paragraph("{{a}}"),
        parts={"word/media/a.bin": b"", "word/media/b.bin": b""},
        compression=zipfile.ZIP_STORED,
    )
    padding = 10 * 1024 * 1024 - len(content)
    content = documents.docx(
        documents.paragraph("{{a}}"),
        parts={"word/media/a.bin": bytes(padding), "word/media/b.bin": b""},
        compression=zipfile.ZIP_STORED,
    )
    assert len(content) == 10 * 1024 * 1024

    assert _upload(client, content).status_code == 201


@pytest.mark.parametrize("content_type", [DOTX, f"{DOCX}; charset=binary"])
def test_accepts_both_word_content_types(
    client: testclient.TestClient, content_type: str
) -> None:
    """Checks the two content types of the contract."""
    response = _upload(client, content_type=content_type)

    assert response.status_code == 201


@pytest.mark.parametrize(
    "content_type",
    ["", "text/plain", "application/octet-stream", "multipart/form-data"],
)
def test_refuses_other_content_types(
    client: testclient.TestClient, content_type: str
) -> None:
    """Checks the 415 response."""
    response = _upload(client, content_type=content_type)

    _assert_error(response, 415, "unsupported_media_type")


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/templates"),
        ("POST", "/api/templates?filename="),
        ("POST", "/api/templates?filename=secret" + "x" * 250),
        ("GET", "/api/templates/secret-id"),
        ("DELETE", "/api/templates/secret-id"),
    ],
)
def test_invalid_parameters_use_the_error_body(
    client: testclient.TestClient, method: str, path: str
) -> None:
    """Checks that refusals do not repeat what was submitted."""
    message = _assert_error(
        client.request(method, path), 422, "invalid_request"
    )

    assert "secret" not in message


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_unknown_templates_are_not_found(
    client: testclient.TestClient, method: str
) -> None:
    """Checks the 404 response."""
    response = client.request(method, f"/api/templates/{uuid.uuid4()}")

    _assert_error(response, 404, "template_not_found")
