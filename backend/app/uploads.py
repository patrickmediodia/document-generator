"""Reads a request body within limits of size and time."""

import asyncio
from collections.abc import AsyncIterator
import contextlib

import fastapi

from app import api_models
from app import errors
from app.word import media_types

BODY_SECONDS = 30.0


@contextlib.asynccontextmanager
async def body_limit(too_slow: str) -> AsyncIterator[None]:
    """Limits how long a request's body can take to arrive.

    Args:
        too_slow: What to tell a client whose body takes too long.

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
            too_slow,
            close=True,
        ) from error


# How much of a refused upload is read, and thrown away, before answering.
MAX_DISCARDED_BYTES = 1024 * 1024 * 1024


async def read_within(request: fastapi.Request, keep: int) -> bytes | None:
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


async def discard(request: fastapi.Request) -> None:
    """Reads and throws away the body of a refused upload."""
    await read_within(request, keep=0)


MAX_UPLOAD_BYTES = 10 * 1024 * 1024


async def read(request: fastapi.Request) -> bytes:
    """Checks an upload's content type and size, then reads it.

    Returns:
        The file.

    Raises:
        errors.RefusedError: It is not a Word document type or is too large.
    """
    media = request.headers.get("content-type", "").partition(";")[0]
    if media.strip().lower() not in media_types.FILES:
        await discard(request)
        raise errors.RefusedError(
            api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            "Send a .docx or .dotx file with its Word content type.",
        )
    content = await read_within(request, keep=MAX_UPLOAD_BYTES)
    if content is None:
        raise errors.RefusedError(
            api_models.ErrorCode.FILE_TOO_LARGE,
            "The file is over 10 MB. Make it smaller, for example by "
            "compressing its pictures, then upload it again.",
        )
    return content
