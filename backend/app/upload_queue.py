"""Gives each upload and filling its turn, first come, first served."""

import asyncio
from collections.abc import AsyncIterator, Iterator
import contextlib

import fastapi
from starlette import requests

from app import api_models
from app import errors
from app import uploads

# Uploads being received, waiting or being checked.
PLACES = 16
CHECKS_AT_ONCE = 3
WAIT_SECONDS = 10.0


BUSY = (
    api_models.ErrorCode.SERVER_BUSY,
    "Many files are being checked just now. Try again in a minute.",
)
_TOO_SLOW = "The upload took too long to arrive. Try again."
FILLING_BUSY = (
    api_models.ErrorCode.SERVER_BUSY,
    "Many documents are being made just now. Try again in a minute.",
)


class UploadQueue:
    """Counts uploads and lets a few of them be checked at a time."""

    def __init__(self) -> None:
        """Starts with every place and turn free."""
        self._taken = 0
        # Waiters get the semaphore in the order they asked for it.
        self._turns = asyncio.Semaphore(CHECKS_AT_ONCE)

    @contextlib.contextmanager
    def _place(self) -> Iterator[bool]:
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
    async def _turn(
        self, busy: tuple[api_models.ErrorCode, str]
    ) -> AsyncIterator[None]:
        """Waits for a turn to work on a document.

        Args:
            busy: The refusal of a wait that is too long.

        Raises:
            errors.RefusedError: The wait was too long.
        """
        try:
            async with asyncio.timeout(WAIT_SECONDS):
                await self._turns.acquire()
        except TimeoutError as error:
            raise errors.RefusedError(*busy) from error
        try:
            yield
        finally:
            self._turns.release()

    @contextlib.asynccontextmanager
    async def _awaited_turn(
        self, request: fastapi.Request, busy: tuple[api_models.ErrorCode, str]
    ) -> AsyncIterator[None]:
        """Waits for a turn for a client that is still there.

        Raises:
            errors.RefusedError: The wait was too long.
            requests.ClientDisconnect: The client left before its turn.
        """
        async with self._turn(busy):
            # Nobody would see the result, and a retry would repeat the work
            # or store a file twice.
            if await request.is_disconnected():
                raise requests.ClientDisconnect
            yield

    @contextlib.asynccontextmanager
    async def hold(self, request: fastapi.Request) -> AsyncIterator[None]:
        """Holds a place and a turn for work on a stored file.

        Args:
            request: The request, whose body has been read.

        Raises:
            errors.RefusedError: There is no place or turn.
            requests.ClientDisconnect: The client left before its turn.
        """
        with self._place() as placed:
            if not placed:
                raise errors.RefusedError(*FILLING_BUSY)
            async with self._awaited_turn(request, FILLING_BUSY):
                yield

    @contextlib.asynccontextmanager
    async def admit(self, request: fastapi.Request) -> AsyncIterator[bytes]:
        """Receives an upload and lets it through when its turn comes.

        The upload holds a place from before its body is read, and a turn for
        as long as the context lasts.

        Args:
            request: The upload, whose body is unread.

        Yields:
            The file.

        Raises:
            errors.RefusedError: There is no place or turn, or the body cannot
                be accepted.
            requests.ClientDisconnect: The client left before its turn.
        """
        with self._place() as placed:
            async with uploads.body_limit(_TOO_SLOW):
                if not placed:
                    await uploads.discard(request)
                    raise errors.RefusedError(*BUSY)
                content = await uploads.read(request)
            async with self._awaited_turn(request, BUSY):
                yield content
