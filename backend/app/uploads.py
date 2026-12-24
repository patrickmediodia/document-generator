"""Reads an upload within its limits of size and time."""

import asyncio
from collections.abc import AsyncIterator
import contextlib

import fastapi

from app import api_models
from app import errors
from app import upload_queue
from app.word import media_types

BODY_SECONDS = 30.0


@contextlib.asynccontextmanager
async def _body_limit() -> AsyncIterator[None]:
    """Limits how long an upload's body can take to arrive.

    Raises:
        errors.RefusedError: It took too long. The connection closes, because
            the client is still sending.
    """
    try:
        async with asyncio.timeout(BODY_SECONDS):
            yield
    except TimeoutError as error:
        raise errors.RefusedError(
            api_models.ErrorCode.SERVER_BUSY,
            "The upload took too long to arrive. Try again.",
            close=True,
        ) from error


# How much of a refused upload is read, and thrown away, before answering.
MAX_DISCARDED_BYTES = 1024 * 1024 * 1024


async def _read_body(request: fastapi.Request, keep: int) -> bytes | None:
    """Reads a body to its end, keeping it only if it is small enough.

    The server drops the connection if it answers while a client is still
    sending, and the client then sees a network error instead of the refusal.
    So the body of a refused upload is read and thrown away first.

    Args:
        request: The upload.
        keep: The largest size to return.

    Returns:
        The body, or None if it is larger than that.
    """
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > MAX_DISCARDED_BYTES:
        return None
    size = 0
    body = bytearray()
    async for chunk in request.stream():
        size += len(chunk)
        if size <= keep:
            body += chunk
            continue
        body.clear()
        if size > MAX_DISCARDED_BYTES:
            return None
    return bytes(body) if size <= keep else None


MAX_UPLOAD_BYTES = 10 * 1024 * 1024


async def _read(request: fastapi.Request) -> bytes:
    """Checks an upload's content type and size, then reads it.

    Returns:
        The file.

    Raises:
        errors.RefusedError: It is not a Word document type or is too large.
    """
    media = request.headers.get("content-type", "").partition(";")[0]
    if media.strip().lower() not in media_types.FILES:
        await _read_body(request, keep=0)
        raise errors.RefusedError(
            api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            "Send a .docx or .dotx file with its Word content type.",
        )
    content = await _read_body(request, keep=MAX_UPLOAD_BYTES)
    if content is None:
        raise errors.RefusedError(
            api_models.ErrorCode.FILE_TOO_LARGE,
            "The file is over 10 MB. Make it smaller, for example by "
            "compressing its pictures, then upload it again.",
        )
    return content


@contextlib.asynccontextmanager
async def received(
    request: fastapi.Request, queue: upload_queue.UploadQueue
) -> AsyncIterator[bytes]:
    """Receives an upload and waits for its turn.

    The upload holds a place from before its body is read, and a turn for as
    long as the context lasts.

    Args:
        request: The upload, whose body is unread.
        queue: The places and turns.

    Yields:
        The file.

    Raises:
        errors.RefusedError: There is no place or turn, or the body cannot be
            accepted.
    """
    with queue.place() as placed:
        async with _body_limit():
            if not placed:
                await _read_body(request, keep=0)
                raise errors.RefusedError(*upload_queue.BUSY)
            content = await _read(request)
        async with queue.turn():
            yield content
