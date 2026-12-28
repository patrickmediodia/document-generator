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

from app.web import early_answers

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
HEADERS = {"host": "localhost", "content-type": DOCX}
MEGABYTE = bytes(1024 * 1024)
_EVERY_TEMPLATE = "SELECT id FROM templates"


def _body(megabytes: int) -> Iterator[types.Message]:
    for _ in range(megabytes):
        # New bytes each time, so that keeping a chunk takes memory.
        chunk = bytes(len(MEGABYTE))
        yield {"type": "http.request", "body": chunk, "more_body": True}
    yield {"type": "http.request", "body": b"", "more_body": False}


@pytest.mark.parametrize(("declared", "read_before"), [(True, 0), (False, 11)])
def test_refuses_an_oversized_body_before_its_end(
    tmp_path: pathlib.Path, declared: bool, read_before: int
) -> None:
    """Checks the refusal as soon as the size is known, and the rest after."""
    headers = dict(HEADERS)
    if declared:
        headers["content-length"] = str(30 * len(MEGABYTE))
    else:
        headers["transfer-encoding"] = "chunked"
    answer = asgi.Answer()

    status, payload, read = asgi.upload(
        tmp_path, headers, _body(30), answer=answer
    )

    assert (status, answer.read_before, read) == (413, read_before, 31)
    assert answer.headers["connection"] == "close"
    assert isinstance(payload, dict)
    assert payload["code"] == "file_too_large"
    assert not stores.query(tmp_path, _EVERY_TEMPLATE)


@pytest.mark.parametrize(
    ("content_type", "refusal"),
    # The status, and how much is read before it is sent.
    [(DOCX, (413, 11)), ("text/plain", (415, 0))],
)
@pytest.mark.parametrize(
    "length",
    [
        {"content-length": str(1024**3 + 1)},
        {"transfer-encoding": "chunked"},
    ],
    ids=["declared", "endless"],
)
def test_limits_how_much_of_a_refused_body_is_taken_in(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    length: dict[str, str],
    content_type: str,
    refusal: tuple[int, int],
) -> None:
    """Checks that taking in the rest has its own limit."""
    status, read_before = refusal
    # A low limit keeps the test small even if the body were kept.
    monkeypatch.setattr(
        early_answers, "MAX_DISCARDED_BYTES", 20 * len(MEGABYTE)
    )
    if "content-length" in length:
        # A declared size over the limit for a file is refused unread.
        read_before = 0
    answer = asgi.Answer()

    answered, _, read = asgi.upload(
        tmp_path,
        {**HEADERS, **length, "content-type": content_type},
        asgi.chunks(MEGABYTE, limit=21),
        answer=answer,
    )

    assert (answered, answer.read_before, read) == (status, read_before, 21)
    assert not stores.query(tmp_path, _EVERY_TEMPLATE)


def test_takes_in_at_most_a_gigabyte() -> None:
    """Checks the limit that the test above lowers."""
    assert early_answers.MAX_DISCARDED_BYTES == 1024**3


@pytest.mark.parametrize(
    ("content_type", "status"), [(DOCX, 413), ("text/plain", 415)]
)
def test_keeps_no_refused_body_in_memory(
    tmp_path: pathlib.Path, content_type: str, status: int
) -> None:
    """Checks that a body is thrown away as it arrives."""
    headers = {
        **HEADERS,
        "content-type": content_type,
        "transfer-encoding": "chunked",
    }

    tracemalloc.start()
    try:
        answered, _, read = asgi.upload(tmp_path, headers, _body(40))
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert (answered, read) == (status, 41)
    # An accepted upload of up to 10 MB may be held while it is read.
    assert peak < 20 * len(MEGABYTE)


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
