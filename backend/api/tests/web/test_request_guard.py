"""Tests who may ask for a document, and how much they may send."""

from collections.abc import Iterator
import pathlib
import uuid

import asgi
from fastapi import testclient
import httpx2
import pytest
from starlette import types

PATH = f"/api/templates/{uuid.uuid4()}/documents"
MEGABYTE = 1024 * 1024
HEADERS = {"host": "localhost", "content-type": "application/json"}


def _body(size: int) -> bytes:
    """Builds answers of an exact size whose last answer has the wrong type.

    The wrong type gets the request refused after it has been admitted.

    Returns:
        The request body.
    """
    start, end = b'{"format":"word","answers":{"a":"', b'","b":null}}'
    return start + b"x" * (size - len(start) - len(end)) + end


def _messages(body: bytes) -> Iterator[types.Message]:
    step = 64 * 1024
    for start in range(0, len(body), step):
        yield {
            "type": "http.request",
            "body": body[start : start + step],
            "more_body": start + step < len(body),
        }


def _code(payload: object) -> object:
    assert isinstance(payload, dict)
    return payload["code"]


@pytest.mark.parametrize(
    "headers",
    [
        {"host": "example.com"},
        {"host": "localhost", "sec-fetch-site": "cross-site"},
        {"host": "localhost", "origin": "http://example.com"},
    ],
    ids=["host", "site", "origin"],
)
def test_refuses_another_source_before_reading_the_body(
    tmp_path: pathlib.Path, headers: dict[str, str]
) -> None:
    """Checks that nothing is read from a refused request."""
    status, payload, read = asgi.upload(
        tmp_path,
        {"content-type": "application/json", **headers},
        asgi.chunks(b"x", limit=0),
        path=PATH,
    )

    assert (status, _code(payload), read) == (403, "request_not_allowed", 0)


@pytest.mark.parametrize(
    ("size", "status", "code"),
    [
        (MEGABYTE, 422, "invalid_request"),
        (MEGABYTE + 1, 413, "answers_too_large"),
    ],
    ids=["at-the-limit", "over"],
)
def test_limits_the_body_to_one_megabyte(
    tmp_path: pathlib.Path, size: int, status: int, code: str
) -> None:
    """Checks that the size limit is inclusive."""
    result, payload, _ = asgi.upload(
        tmp_path, HEADERS, _messages(_body(size)), path=PATH
    )

    assert (result, _code(payload)) == (status, code)


def _post(client: testclient.TestClient, content: bytes) -> httpx2.Response:
    return client.post(
        PATH, content=content, headers={"content-type": "application/json"}
    )


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"secret",
        b'{"format":"word","answers": "secret"}',
        b'{"secret": {}}',
        b'{"format":"word","answers": {"filename": null}}',
        b'{"format":"word","answers": {"a": ["secret"]}}',
        b'{"format":"word","answers": {"a": 1.5}}',
        b'{"format":"word","answers": {"a": "secret\xff"}}',
        b"[" * 500_000,
        b'{"format":"word","answers": {"a": ' + b"9" * 10_000 + b"}}",
    ],
    ids=[
        "empty",
        "not-json",
        "not-an-object",
        "no-answers",
        "null",
        "list",
        "fraction",
        "not-utf-8",
        "too-deep",
        "huge-number",
    ],
)
def test_refuses_unreadable_answers_without_repeating_them(
    client: testclient.TestClient, content: bytes
) -> None:
    """Checks the 422 body for bad JSON and wrong shapes."""
    response = _post(client, content)

    assert response.status_code == 422
    payload: object = response.json()
    assert isinstance(payload, dict)
    assert payload["code"] == "invalid_request"
    assert "secret" not in str(payload["message"])
    assert "answers" in str(payload["message"])
