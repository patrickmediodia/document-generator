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
        errors.RefusedError: It took too long.
    """
    try:
        async with asyncio.timeout(BODY_SECONDS):
            yield
    except TimeoutError as error:
        raise errors.RefusedError(
            api_models.ErrorCode.SERVER_BUSY, too_slow
        ) from error


async def read_within(request: fastapi.Request, keep: int) -> bytes | None:
    """Reads a body, as far as it is small enough.

    Args:
        request: The upload.
        keep: The largest size to return.

    Returns:
        The body, or None as soon as it is known to be larger than that.
    """
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > keep:
        return None
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > keep:
            return None
        body += chunk
    return bytes(body)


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
