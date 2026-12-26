"""Tests how upload bodies are read and what is logged about them."""

from collections.abc import Iterator
import logging
import pathlib
import tracemalloc

import asgi
import documents
from fastapi import testclient
import pytest
from starlette import types
import stores

from app.processing import uploads

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
HEADERS = {"host": "localhost", "content-type": DOCX}
MEGABYTE = bytes(1024 * 1024)
_EVERY_TEMPLATE = "SELECT id FROM templates"


def _body(megabytes: int) -> Iterator[types.Message]:
    for _ in range(megabytes):
        yield {"type": "http.request", "body": MEGABYTE, "more_body": True}
    yield {"type": "http.request", "body": b"", "more_body": False}


@pytest.mark.parametrize("declared", [True, False])
def test_reads_an_oversized_body_to_its_end_before_refusing(
    tmp_path: pathlib.Path, declared: bool
) -> None:
    """Checks that a client still sending gets the answer, not a reset."""
    headers = dict(HEADERS)
    if declared:
        headers["content-length"] = str(30 * len(MEGABYTE))

    status, payload, read = asgi.upload(tmp_path, headers, _body(30))

    assert (status, read) == (413, 31)
    assert isinstance(payload, dict)
    assert payload["code"] == "file_too_large"
    assert not stores.query(tmp_path, _EVERY_TEMPLATE)


def test_refuses_a_declared_size_beyond_reading_without_reading(
    tmp_path: pathlib.Path,
) -> None:
    """Checks the early refusal from Content-Length."""
    status, _, read = asgi.upload(
        tmp_path,
        {**HEADERS, "content-length": str(1024**3 + 1)},
        asgi.chunks(MEGABYTE, limit=0),
    )

    assert (status, read) == (413, 0)


def test_reads_at_most_a_gigabyte_of_an_oversized_upload() -> None:
    """Checks the limit that the next test lowers."""
    assert uploads.MAX_DISCARDED_BYTES == 1024**3


def test_stops_reading_an_endless_body(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that reading to the end has its own limit."""
    # A low limit keeps the test small even if the body were kept.
    monkeypatch.setattr(uploads, "MAX_DISCARDED_BYTES", 20 * len(MEGABYTE))

    status, _, read = asgi.upload(
        tmp_path, HEADERS, asgi.chunks(MEGABYTE, limit=21)
    )

    assert (status, read) == (413, 21)
    assert not stores.query(tmp_path, _EVERY_TEMPLATE)


@pytest.mark.parametrize(
    ("content_type", "status"), [(DOCX, 413), ("text/plain", 415)]
)
def test_keeps_no_refused_body_in_memory(
    tmp_path: pathlib.Path, content_type: str, status: int
) -> None:
    """Checks that a body is thrown away as it is read."""
    headers = {**HEADERS, "content-type": content_type}

    tracemalloc.start()
    try:
        answered, _, read = asgi.upload(tmp_path, headers, _body(40))
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert (answered, read) == (status, 41)
    # An accepted upload of up to 10 MB may be held while it is read.
    assert peak < 20 * len(MEGABYTE)


@pytest.mark.parametrize(
    ("headers", "limit"),
    [({"content-length": str(1024**3 + 1)}, 0), ({}, 21)],
    ids=["declared", "endless"],
)
def test_limits_how_much_of_a_wrong_type_is_read(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    headers: dict[str, str],
    limit: int,
) -> None:
    """Checks that the 415 answer has the same bounds as the 413 one."""
    if not headers:
        monkeypatch.setattr(uploads, "MAX_DISCARDED_BYTES", 20 * len(MEGABYTE))

    status, _, read = asgi.upload(
        tmp_path,
        {"host": "localhost", "content-type": "text/plain", **headers},
        asgi.chunks(MEGABYTE, limit=limit),
    )

    assert (status, read) == (415, limit)


def test_an_interrupted_upload_stores_nothing_and_logs_no_error(
    tmp_path: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks a client that disconnects part way through."""
    half = documents.docx(documents.paragraph("{{a}}"))
    messages: list[types.Message] = [
        {"type": "http.request", "body": half, "more_body": True},
        {"type": "http.disconnect"},
    ]

    status, _, read = asgi.upload(tmp_path, HEADERS, iter(messages))

    assert (status, read) == (400, 2)
    assert not stores.query(tmp_path, _EVERY_TEMPLATE)
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.parametrize(
    "content",
    [
        documents.docx(documents.paragraph("Marked4711 {{Marked4711field}}")),
        documents.docx(documents.paragraph("Marked4711 {{Marked4711")),
        documents.docx(documents.paragraph("Marked4711")),
        documents.docx("<w:p>Marked4711"),
        documents.docx(parts={"a.xml": "<!DOCTYPE Marked4711><a/>"}),
        documents.docx(
            documents.paragraph("{{Marked4711}}")
            + documents.control(documents.DATE, tag="Marked4711")
        ),
    ],
    ids=["accepted", "notice", "no-fields", "damaged", "unsafe", "conflict"],
)
def test_document_text_is_never_logged(
    client: testclient.TestClient,
    content: bytes,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Checks every log record and the process's own output."""
    caplog.set_level(logging.DEBUG)

    client.post(
        "/api/templates?filename=a.docx",
        content=content,
        headers={"content-type": DOCX},
    )

    output = capfd.readouterr()
    assert "marked4711" not in (caplog.text + output.out + output.err).lower()


def test_takes_a_word_type_in_any_spelling(tmp_path: pathlib.Path) -> None:
    """Checks capitals, spaces and a parameter in the content type."""
    content = documents.docx(documents.paragraph("{{a}}"))
    messages: list[types.Message] = [
        {"type": "http.request", "body": content, "more_body": False},
        # For the look at whether the client is still there.
        {"type": "http.request", "body": b"", "more_body": False},
    ]
    headers = {**HEADERS, "content-type": f" {DOCX.upper()} ; charset=x"}

    status, _, _ = asgi.upload(tmp_path, headers, iter(messages))

    assert status == 201
