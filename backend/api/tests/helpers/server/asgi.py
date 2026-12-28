"""Sends one request to an application without reading its body first."""

import asyncio
from collections.abc import Iterator
import dataclasses
import json
import pathlib

import apps
import fastapi
from starlette import types


@dataclasses.dataclass
class Answer:
    """What was seen when the answer's content was sent."""

    headers: dict[str, str] = dataclasses.field(default_factory=dict)
    read_before: int = -1


def upload(
    directory: pathlib.Path,
    headers: dict[str, str],
    messages: Iterator[types.Message],
    method: str = "POST",
    path: str = "/api/templates",
    answer: Answer | None = None,
) -> tuple[int, object, int]:
    """Runs one request against a fresh application.

    Args:
        directory: The data directory, which is prepared first.
        headers: The request headers.
        messages: What the client sends, one message for each read.
        method: The request method.
        path: The request path.
        answer: Filled in with what was seen at the answer.

    Returns:
        The status, the response body and how many messages were read.
    """
    application = apps.create(directory)
    scope: types.Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"filename=a.docx",
        "headers": [
            (name.encode(), value.encode()) for name, value in headers.items()
        ],
        "client": ("127.0.0.1", 1),
        "server": ("127.0.0.1", 8000),
    }
    return asyncio.run(_run(application, scope, messages, answer or Answer()))


async def _run(
    application: fastapi.FastAPI,
    scope: types.Scope,
    messages: Iterator[types.Message],
    answer: Answer,
) -> tuple[int, object, int]:
    read = 0
    status = 0
    body = bytearray()

    async def receive() -> types.Message:
        nonlocal read
        read += 1
        return next(messages)

    async def send(message: types.Message) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = int(message["status"])
            answer.headers = {
                name.decode(): value.decode()
                for name, value in message["headers"]
            }
        else:
            if answer.read_before < 0:
                answer.read_before = read
            body.extend(message.get("body", b""))

    async with application.router.lifespan_context(application) as state:
        # A server hands the lifespan's state to every request.
        scope["state"] = dict(state or {})
        await application(scope, receive, send)
    payload: object = json.loads(body) if body else None
    return status, payload, read


def chunks(chunk: bytes, limit: int) -> Iterator[types.Message]:
    """Yields the messages of a body that does not end when it should.

    The body is bounded, so that an application that reads too far fails the
    test instead of filling memory.

    Args:
        chunk: What each message carries.
        limit: How many messages the application may read.

    Yields:
        Each message.

    Raises:
        AssertionError: The application read more messages than allowed.
    """
    for _ in range(limit):
        yield {"type": "http.request", "body": chunk, "more_body": True}
    raise AssertionError(f"Read more than {limit} body messages")
