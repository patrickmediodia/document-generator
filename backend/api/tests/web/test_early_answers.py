"""Tests answers that are sent before the request's body has arrived."""

import asyncio
from collections.abc import Awaitable, Callable, Iterator
import contextlib
import pathlib
import socket
import threading
import time

import apps
import controlled_time
import pytest
from starlette import types
import uvicorn

from app.processing import uploads
from app.web import early_answers

_ANSWER = b"refused"
_LENGTH = (b"content-length", str(len(_ANSWER)).encode())
_CHUNKED = [(b"transfer-encoding", b"chunked")]


async def _settle() -> None:
    for _ in range(20):
        await asyncio.sleep(0)


class _Exchange:
    """One request, whose body arrives when the test says."""

    def __init__(
        self,
        headers: list[tuple[bytes, bytes]],
        delay: float = 0,
        reads: int = 0,
        kind: str = "http",
        parts: tuple[bytes, ...] = (_ANSWER,),
    ) -> None:
        """Starts a request to an application that answers on its own.

        Args:
            headers: The request headers.
            delay: How long the application takes to answer.
            reads: How many messages the application reads first.
            kind: The type of the connection.
            parts: What the application sends the answer's content in.
        """
        self.sent: list[types.Message] = []
        self.read = 0
        self._delay = delay
        self._reads = reads
        self._parts = parts
        self._messages: asyncio.Queue[types.Message] = asyncio.Queue()
        scope: types.Scope = {"type": kind, "headers": headers}
        middleware = early_answers.EarlyAnswers(self._application)

        async def run() -> None:
            await middleware(scope, self._receive, self._send)

        self.task = asyncio.create_task(run())

    async def _application(
        self,
        scope: types.Scope,
        receive: types.Receive,
        send: types.Send,
    ) -> None:
        del scope
        for _ in range(self._reads):
            await receive()
        if self._delay:
            await asyncio.sleep(self._delay)
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [_LENGTH],
            }
        )
        for number, part in enumerate(self._parts, start=1):
            await send(
                {
                    "type": "http.response.body",
                    "body": part,
                    "more_body": number < len(self._parts),
                }
            )

    async def _receive(self) -> types.Message:
        message = await self._messages.get()
        self.read += 1
        return message

    async def _send(self, message: types.Message) -> None:
        self.sent.append(message)

    def send(self, chunk: bytes = b"x", more: bool = True) -> None:
        """Sends part of the body."""
        self._messages.put_nowait(
            {"type": "http.request", "body": chunk, "more_body": more}
        )

    def disconnect(self) -> None:
        """Ends the connection."""
        self._messages.put_nowait({"type": "http.disconnect"})

    def content(self) -> bytes:
        """Joins the answer's content.

        Returns:
            What the client has of the answer.
        """
        return b"".join(message.get("body", b"") for message in self.sent)

    def headers(self) -> dict[bytes, bytes]:
        """Reads the answer's headers.

        Returns:
            The headers.
        """
        return dict(self.sent[0]["headers"])


def _run(test: Callable[[], Awaitable[None]]) -> None:
    async def run() -> None:
        await test()

    with asyncio.Runner(loop_factory=controlled_time.Loop) as runner:
        runner.run(run())


async def _pass(seconds: float) -> None:
    loop = asyncio.get_running_loop()
    assert isinstance(loop, controlled_time.Loop)
    await _settle()
    loop.now += seconds
    await _settle()


@pytest.mark.parametrize(
    "headers", [_CHUNKED, [(b"content-length", b"9")]], ids=["chunked", "sized"]
)
def test_answers_at_once_and_ends_after_the_body(
    headers: list[tuple[bytes, bytes]],
) -> None:
    """Checks the whole answer first, then the end once the body is in."""

    async def test() -> None:
        exchange = _Exchange(headers)
        await _settle()

        assert exchange.content() == _ANSWER
        assert exchange.headers()[b"connection"] == b"close"
        assert exchange.sent[-1]["more_body"]
        exchange.send()
        await _settle()
        assert not exchange.task.done()
        exchange.send(more=False)
        await _settle()

        assert exchange.task.done()
        assert not exchange.sent[-1].get("more_body", False)
        assert exchange.read == 2

    _run(test)


def test_sends_every_part_of_an_answer_before_reading_the_body() -> None:
    """Checks an answer that the application sends in two parts."""

    async def test() -> None:
        exchange = _Exchange(_CHUNKED, parts=(_ANSWER[:3], _ANSWER[3:]))
        await _settle()

        assert exchange.content() == _ANSWER
        assert exchange.read == 0
        exchange.send(more=False)
        await _settle()

        assert exchange.task.done()
        assert not exchange.sent[-1].get("more_body", False)

    _run(test)


def test_ends_thirty_seconds_after_the_request_however_it_trickles() -> None:
    """Checks that a sender cannot extend the time."""

    async def test() -> None:
        exchange = _Exchange(_CHUNKED, delay=20)
        await _pass(20)
        assert exchange.content() == _ANSWER
        for _ in range(9):
            exchange.send()
            await _pass(1)
        await _pass(0.999)
        assert not exchange.task.done()

        await _pass(0.001)

        assert exchange.task.done()
        assert not exchange.sent[-1].get("more_body", False)

    _run(test)


def test_gives_no_time_after_an_answer_that_came_too_late() -> None:
    """Checks an answer sent when the thirty seconds are over."""

    async def test() -> None:
        exchange = _Exchange(_CHUNKED, delay=30)
        await _pass(30)

        assert exchange.task.done()
        assert exchange.content() == _ANSWER

    _run(test)


def test_ends_when_the_client_leaves() -> None:
    """Checks that nobody is waited for."""

    async def test() -> None:
        exchange = _Exchange(_CHUNKED)
        await _settle()

        exchange.disconnect()
        await _settle()

        assert exchange.task.done()

    _run(test)


@pytest.mark.parametrize(
    ("headers", "reads"),
    [([], 0), ([(b"content-length", b"0")], 0), (_CHUNKED, 1)],
    ids=["no-body", "empty-body", "body-read"],
)
def test_leaves_other_answers_as_they_are(
    headers: list[tuple[bytes, bytes]], reads: int
) -> None:
    """Checks requests whose body has nothing left to arrive."""

    async def test() -> None:
        exchange = _Exchange(headers, reads=reads)
        exchange.send(more=False)
        await _settle()

        assert exchange.task.done()
        assert exchange.headers() == dict([_LENGTH])
        assert exchange.sent[1:] == [
            {"type": "http.response.body", "body": _ANSWER}
        ]
        assert exchange.read == reads

    _run(test)


def test_leaves_the_server_start_and_stop_alone() -> None:
    """Checks a connection that is not a request."""

    async def test() -> None:
        exchange = _Exchange(_CHUNKED, kind="lifespan")
        await _settle()

        assert exchange.task.done()
        assert exchange.headers() == dict([_LENGTH])

    _run(test)


# Long enough to tell an answer at once from one that waits for the limit.
_SHORT = 2.0
_DOCX = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_MEGABYTE = 1024 * 1024


@pytest.fixture(name="port")
def _server(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[int]:
    monkeypatch.setattr(uploads, "BODY_SECONDS", _SHORT)
    server = uvicorn.Server(
        uvicorn.Config(apps.create(data_directory), log_config=None)
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        thread = threading.Thread(target=server.run, args=([listener],))
        thread.start()
        try:
            while not server.started:
                assert thread.is_alive()
                time.sleep(0.01)
            yield int(listener.getsockname()[1])
        finally:
            server.should_exit = True
            thread.join()


def _head(length: int, host: str = "localhost", kind: str = _DOCX) -> bytes:
    return (
        "POST /api/templates?filename=a.docx HTTP/1.1\r\n"
        f"Host: {host}\r\nContent-Type: {kind}\r\n"
        f"Content-Length: {length}\r\n\r\n"
    ).encode()


def _receive_answer(connection: socket.socket) -> bytes:
    """Reads one whole JSON answer.

    Returns:
        The answer.
    """
    answer = b""
    while not answer.endswith(b"}"):
        chunk = connection.recv(65536)
        assert chunk, "closed before the answer was complete"
        answer += chunk
    return answer


def _closed_after(connection: socket.socket, sender: str) -> float:
    """Sends as a slow or silent client until the server closes.

    Returns:
        The seconds it took.
    """
    began = time.monotonic()
    connection.settimeout(0.2)
    while time.monotonic() - began < _SHORT + 3:
        with contextlib.suppress(TimeoutError):
            if not connection.recv(65536):
                return time.monotonic() - began
        if sender == "slow":
            connection.sendall(b"x")
    pytest.fail("The connection stayed open.")


@pytest.mark.parametrize("sender", ["slow", "one more byte", "silent"])
@pytest.mark.parametrize(
    ("host", "kind", "status"),
    [("example.com", _DOCX, 403), ("localhost", "text/plain", 415)],
)
def test_closes_a_refused_sender_in_time(
    port: int, sender: str, host: str, kind: str, status: int
) -> None:
    """Checks the server itself, which stops waiting only when told."""
    with socket.create_connection(("127.0.0.1", port), timeout=1) as connection:
        connection.sendall(_head(1000, host, kind) + b"x")

        answer = _receive_answer(connection)

        assert answer.startswith(f"HTTP/1.1 {status} ".encode())
        assert b"connection: close\r\n" in answer
        if sender == "one more byte":
            connection.sendall(b"x")
        assert _closed_after(connection, sender) < _SHORT + 1


def test_a_fast_sender_of_a_refused_file_gets_the_answer(port: int) -> None:
    """Checks that the connection is not reset under a client that sends."""
    size = 60 * _MEGABYTE
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(_head(size) + bytes(size))

        assert _receive_answer(connection).startswith(b"HTTP/1.1 413 ")
        assert not connection.recv(1)


def test_keeps_the_connection_after_a_body_that_arrived(port: int) -> None:
    """Checks that a refusal of a whole body closes nothing."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        for _ in range(2):
            connection.sendall(_head(1) + b"x")

            answer = _receive_answer(connection)

            assert answer.startswith(b"HTTP/1.1 422 ")
            assert b"connection: close\r\n" not in answer
