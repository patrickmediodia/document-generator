"""Gives work its place and turn, first come, first served."""

import asyncio
from collections.abc import AsyncIterator, Iterator
import contextlib

import fastapi
from starlette import requests

from app import api_models
from app import errors


class WorkQueue:
    """Holds a set number of requests, and lets a few run at a time."""

    def __init__(
        self,
        *,
        at_once: int,
        places: int,
        wait_seconds: float,
        busy: tuple[api_models.ErrorCode, str],
    ) -> None:
        """Starts with every place and turn free.

        Args:
            at_once: The most that have a turn at the same time.
            places: The most held at once, those with a turn included.
            wait_seconds: The longest wait for a turn.
            busy: The refusal when there is no place or the wait is too long.
        """
        self._places = places
        self._wait_seconds = wait_seconds
        self._busy = busy
        self._taken = 0
        # Waiters get the semaphore in the order they asked for it.
        self._turns = asyncio.Semaphore(at_once)

    @contextlib.contextmanager
    def place(self) -> Iterator[None]:
        """Holds one of the places.

        Raises:
            errors.RefusedError: No place is free.
        """
        if self._taken == self._places:
            raise errors.RefusedError(*self._busy)
        self._taken += 1
        try:
            yield
        finally:
            self._taken -= 1

    @contextlib.asynccontextmanager
    async def turn(self, request: fastapi.Request) -> AsyncIterator[None]:
        """Waits for a turn for a client that is still there.

        Args:
            request: The request, whose body has been read.

        Raises:
            errors.RefusedError: The wait was too long.
            requests.ClientDisconnect: The client left before its turn.
        """
        try:
            async with asyncio.timeout(self._wait_seconds):
                await self._turns.acquire()
        except TimeoutError as error:
            raise errors.RefusedError(*self._busy) from error
        try:
            # Nobody would see the result, and a retry would repeat the work
            # or store a file twice.
            if await request.is_disconnected():
                raise requests.ClientDisconnect
            yield
        finally:
            self._turns.release()

    @contextlib.asynccontextmanager
    async def hold(self, request: fastapi.Request) -> AsyncIterator[None]:
        """Holds a place and a turn.

        Args:
            request: The request, whose body has been read.

        Raises:
            errors.RefusedError: There is no place or turn.
            requests.ClientDisconnect: The client left before its turn.
        """
        with self.place():
            async with self.turn(request):
                yield
