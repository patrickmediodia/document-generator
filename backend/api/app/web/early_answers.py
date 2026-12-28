"""Answers at once, then takes in the rest of a request's body."""

import asyncio
import contextlib

from starlette import datastructures
from starlette import types

from app.processing import uploads

# How much of a body is taken in before its connection closes anyway.
MAX_DISCARDED_BYTES = 1024 * 1024 * 1024


def _has_body(scope: types.Scope) -> bool:
    headers = datastructures.Headers(scope=scope)
    return (
        "transfer-encoding" in headers
        or headers.get("content-length", "0") != "0"
    )


class _Request:
    """One request with a body, and its answer."""

    def __init__(self, receive: types.Receive, send: types.Send) -> None:
        self._receive = receive
        self._send = send
        self._arrived = False
        self._size = 0
        # The body and what is thrown away of it share one limit of time.
        self._deadline = (
            asyncio.get_running_loop().time() + uploads.BODY_SECONDS
        )

    async def receive(self) -> types.Message:
        """Passes on what the client sends, and notes where the body ends.

        Returns:
            The message.
        """
        message = await self._receive()
        if message["type"] == "http.disconnect":
            self._arrived = True
        else:
            self._size += len(message.get("body", b""))
            self._arrived = not message.get("more_body", False)
        return message

    async def send(self, message: types.Message) -> None:
        """Passes on the answer, and ends it once the body is taken in.

        The client has the whole answer before the rest of its body is read.
        The connection closes when the answer ends, so it ends only then.

        Args:
            message: A part of the answer.
        """
        if self._arrived:
            await self._send(message)
        elif message["type"] == "http.response.start":
            headers = datastructures.MutableHeaders(scope=message)
            headers["connection"] = "close"
            await self._send(message)
        elif message.get("more_body", False):
            await self._send(message)
        else:
            await self._send({**message, "more_body": True})
            await self._discard()
            await self._send({"type": "http.response.body", "body": b""})

    async def _discard(self) -> None:
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout_at(self._deadline):
                while not self._arrived and self._size <= MAX_DISCARDED_BYTES:
                    await self.receive()


class EarlyAnswers:
    """Middleware for answers that are sent before the body has arrived.

    The server resets a connection that it closes while the client is still
    sending, and the client can then lose the answer. It also stops timing a
    connection once the client sends again after the answer. So the answer goes
    out at once, the rest of the body is thrown away within limits of size and
    time, and the connection closes.
    """

    def __init__(self, app: types.ASGIApp) -> None:
        """Wraps an application.

        Args:
            app: The application whose answers may come early.
        """
        self._app = app

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        """Passes a request on.

        Args:
            scope: The connection.
            receive: Gives what the client sends.
            send: Takes what goes to the client.
        """
        if scope["type"] != "http" or not _has_body(scope):
            await self._app(scope, receive, send)
            return
        request = _Request(receive, send)
        await self._app(scope, request.receive, request.send)
