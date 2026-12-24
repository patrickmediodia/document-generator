"""Shares the document checks among uploads, first come, first served."""

import asyncio
from collections.abc import AsyncIterator
from collections.abc import Iterator
import contextlib

from app import api_models
from app import errors

# Uploads being received, waiting or being checked.
PLACES = 16
CHECKS_AT_ONCE = 3
BODY_SECONDS = 30.0
WAIT_SECONDS = 10.0


def busy() -> errors.RefusedError:
    """Describes a queue with no room.

    Returns:
        The refusal.
    """
    return errors.RefusedError(
        api_models.ErrorCode.SERVER_BUSY,
        "Many files are being checked just now. Try again in a minute.",
    )


@contextlib.asynccontextmanager
async def body_limit() -> AsyncIterator[None]:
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


class UploadQueue:
    """Counts uploads and lets a few of them be checked at a time."""

    def __init__(self) -> None:
        """Starts with every place and turn free."""
        self._taken = 0
        # Waiters get the semaphore in the order they asked for it.
        self._turns = asyncio.Semaphore(CHECKS_AT_ONCE)

    @contextlib.contextmanager
    def place(self) -> Iterator[bool]:
        """Holds one of the places for an upload, if one is free.

        Yields:
            True if the upload has a place.
        """
        if self._taken == PLACES:
            yield False
            return
        self._taken += 1
        try:
            yield True
        finally:
            self._taken -= 1

    @contextlib.asynccontextmanager
    async def turn(self) -> AsyncIterator[None]:
        """Waits for a turn to check and store a document.

        Raises:
            errors.RefusedError: The wait was too long.
        """
        try:
            async with asyncio.timeout(WAIT_SECONDS):
                await self._turns.acquire()
        except TimeoutError as error:
            raise busy() from error
        try:
            yield
        finally:
            self._turns.release()
