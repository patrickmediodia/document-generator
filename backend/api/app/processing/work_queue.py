"""Gives work its place and turn, first come, first served."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
import contextlib

import fastapi
from starlette import requests

from app import api_models
from app import errors
from app.processing import departure


async def _end_wait_on_departure(
    request: fastapi.Request, limit: asyncio.Timeout
) -> None:
    await departure.wait(request)
    # A wait that has run out is ending already.
    if not limit.expired():
        limit.reschedule(asyncio.get_running_loop().time())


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
        self._background: asyncio.Timeout | None = None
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

    async def _take_turn(self, request: fastapi.Request) -> bool:
        """Takes a turn, ending the wait as soon as the client leaves.

        Nothing may be awaited after the turn is taken: the end of the wait
        would then cancel a request that holds it.

        Returns:
            True if the client left, but the turn had come already.

        Raises:
            errors.RefusedError: The wait was too long.
            requests.ClientDisconnect: The client left, and no turn was taken.
        """
        left = False
        try:
            async with asyncio.timeout(self._wait_seconds) as limit:
                watcher = asyncio.create_task(
                    _end_wait_on_departure(request, limit)
                )
                try:
                    stop = self._background
                    if self._turns.locked() and stop and not stop.expired():
                        stop.reschedule(asyncio.get_running_loop().time())
                    await self._turns.acquire()
                finally:
                    left = watcher.done()
                    watcher.cancel()
        except TimeoutError as error:
            if left:
                raise requests.ClientDisconnect from error
            raise errors.RefusedError(*self._busy) from error
        return left

    @contextlib.asynccontextmanager
    async def turn(self, request: fastapi.Request) -> AsyncIterator[None]:
        """Waits for a turn for a client that is still there.

        Args:
            request: The request, whose body has been read.

        Raises:
            errors.RefusedError: The wait was too long.
            requests.ClientDisconnect: The client left before its turn.
        """
        left = await self._take_turn(request)
        try:
            # Nobody would see the result, and a retry would repeat the work
            # or store a file twice.
            if left or await request.is_disconnected():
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

    def spare(self) -> bool:
        """Returns whether a background fill can take a turn now."""
        return not self._turns.locked() and self._background is None

    async def idle(self, work: Callable[[], Awaitable[bytes]]) -> bytes | None:
        """Returns the result of work done on a spare turn, or None."""
        if not self.spare():
            return None
        async with self._turns:
            try:
                async with asyncio.timeout(None) as stop:
                    self._background = stop
                    return await work()
            except TimeoutError:
                return None
            finally:
                self._background = None
