"""Delivers stored previews with bounded, revocable transfers."""

import asyncio
from collections.abc import Callable
import contextlib
import functools
import re
import traceback
import uuid

import fastapi
from fastapi import concurrency
from starlette import types

from app import api_models
from app import errors
from app.authentication import installation
from app.library import gallery_reader
from app.processing import departure
from app.processing import uploads
from app.web import exception_handlers
from app.web import preview_access
from app.web import preview_range

_SEND_SECONDS = 60
_CHUNK = 256 * 1024


async def _check_request(request: fastapi.Request, marker: str) -> str | None:
    headers = request.headers
    checks = headers.getlist("x-preview-check")
    invalid = errors.RefusedError(
        api_models.ErrorCode.INVALID_REQUEST,
        "Send a single preview marker without a query or body.",
    )
    if (
        headers.getlist(marker) != ["1"]
        or request.scope["query_string"]
        or (
            checks
            and (
                len(checks) != 1
                or not re.fullmatch(r'"[a-zA-Z0-9_-]+"', checks[0])
                or "range" in headers
                or "if-range" in headers
            )
        )
    ):
        raise invalid
    async with uploads.body_limit("Preview request timed out."):
        async for chunk in request.stream():
            if chunk:
                raise invalid
    return checks[0] if checks else None


async def _in_thread[T](function: Callable[[], T]) -> T:
    """Runs a read in a thread, and outlasts every cancellation meanwhile.

    A thread cannot be stopped, so whoever holds the read's place may only
    give it back once the thread has finished.

    Returns:
        What the read returns.
    """
    work = asyncio.create_task(concurrency.run_in_threadpool(function))
    try:
        await asyncio.wait([work])
    finally:
        while not work.done():
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.wait([work])
        # asyncio logs a failure that nobody retrieves.
        work.exception()
    return work.result()


def _unsatisfiable(size: int) -> fastapi.Response:
    response = exception_handlers.refusal(
        api_models.ErrorCode.INVALID_REQUEST,
        "The requested byte range is outside this preview.",
        416,
    )
    response.headers["content-range"] = f"bytes */{size}"
    return response


class Transfer(fastapi.Response):
    """Holds a transfer place from loading until the last ASGI send."""

    def __init__(
        self,
        request: fastapi.Request,
        reader: gallery_reader.Reader,
        identifier: uuid.UUID,
        slots: asyncio.BoundedSemaphore,
        *,
        picture: bool = False,
    ) -> None:
        """Keeps the original access context for each release."""
        super().__init__()
        self._request = request
        self._reader = reader
        self._identifier = identifier
        self._slots = slots
        self._picture = picture
        self._access = preview_access.Access(request)
        self._started = False

    def _pin(self) -> tuple[gallery_reader.Preview, str]:
        preview = self._reader.pin(self._identifier, picture=self._picture)
        return preview, preview.validator(self._access.context())

    def _check(self, tag: str) -> None:
        preview, current = self._pin()
        if tag != current:
            raise gallery_reader.Unavailable()
        self._reader.require_current(preview)

    async def response(self) -> fastapi.Response:
        """Returns a checked no-body answer or the deferred transfer."""
        marker = "x-thumbnail" if self._picture else "x-preview"
        check = await _check_request(self._request, marker)
        if check:
            self._access.require()
            with self._access.place():
                await concurrency.run_in_threadpool(self._check, check)
                self._access.require()
            return fastapi.Response(status_code=204)
        return self

    def _slot(self) -> contextlib.AbstractAsyncContextManager[None]:
        if not self._access.local:
            return contextlib.nullcontext()
        if self._slots.locked():
            raise errors.RefusedError(
                api_models.ErrorCode.SERVER_BUSY, installation.PREVIEWS_BUSY
            )
        return self._slots

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        """Stops on departure, the session's end or a blocked connection.

        Raises:
            errors.RefusedError: All transfer places are occupied, or the
                session ended before the first byte.
        """
        with self._access.place():
            async with self._slot(), asyncio.timeout(_SEND_SECONDS):
                sender = asyncio.create_task(
                    self._send_and_let_go(scope, receive, send)
                )
                watchers = (
                    asyncio.create_task(departure.wait(self._request)),
                    asyncio.create_task(self._access.ended()),
                )
                try:
                    await asyncio.wait(
                        (sender, *watchers),
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if sender.done():
                        await sender
                finally:
                    sender.cancel()
                    for watcher in watchers:
                        watcher.cancel()
                    await asyncio.gather(
                        sender, *watchers, return_exceptions=True
                    )
                if sender.cancelled() and not self._started:
                    self._access.require()

    async def _release(self, preview: gallery_reader.Preview) -> None:
        await _in_thread(
            functools.partial(self._reader.require_current, preview)
        )
        self._access.require()

    async def _send_and_let_go(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        try:
            await self._send(scope, receive, send)
        except asyncio.CancelledError as error:
            # A traceback keeps its frames' locals, here the file, in a cycle.
            traceback.clear_frames(error.__traceback__)
            raise

    async def _send(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        self._access.require()
        preview, tag = await _in_thread(self._pin)
        size = len(preview.content)
        interval = (
            None
            if self._picture
            else preview_range.select(self._request.headers, tag, size)
        )
        await self._release(preview)
        if interval is not None and not interval:
            self._started = True
            await _unsatisfiable(size)(scope, receive, send)
            return
        selected = interval or range(size)
        headers = {
            "etag": tag,
            "content-type": "image/png" if self._picture else "application/pdf",
            "content-length": str(len(selected)),
        }
        if not self._picture:
            headers["accept-ranges"] = "bytes"
        if interval:
            headers["content-range"] = (
                f"bytes {interval.start}-{interval.stop - 1}/{size}"
            )
        self.init_headers(headers)
        self._started = True
        await send(
            {
                "type": "http.response.start",
                "status": 206 if interval else 200,
                "headers": self.raw_headers,
            }
        )
        for start in range(selected.start, selected.stop, _CHUNK):
            try:
                await self._release(preview)
            except errors.RefusedError, errors.StorageError:
                # Leave the declared body incomplete so the server aborts it.
                return
            stop = min(start + _CHUNK, selected.stop)
            await send(
                {
                    "type": "http.response.body",
                    "body": preview.content[start:stop],
                    "more_body": stop < selected.stop,
                }
            )
