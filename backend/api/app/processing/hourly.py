"""Does some work every hour, for as long as the app runs."""

import asyncio
from collections.abc import Callable
import contextlib
import logging
import threading
import types
from typing import Self

from fastapi import concurrency

from app import errors

SECONDS: float = 60 * 60
_LOGGER = logging.getLogger("uvicorn.error")

# True once the app stops, so that long work can leave the rest for later.
type Stopping = Callable[[], bool]


class Hourly:
    """Runs work in a thread, the first time one hour after the start.

    A failure is logged, and the work is run again an hour later.
    """

    def __init__(self, work: Callable[[Stopping], None], failure: str) -> None:
        """Sets the work.

        Args:
            work: What is done. It asks its argument whether to stop early.
            failure: What the log says, before the cause, when the work fails.
        """
        self._work = work
        self._failure = failure
        # Both are set: one wakes the event loop, the other the work's thread.
        self._stop = asyncio.Event()
        self._stopping = threading.Event()
        self._task: asyncio.Task[None] | None = None

    async def _run_once(self) -> None:
        running = asyncio.ensure_future(
            concurrency.run_in_threadpool(self._work, self._stopping.is_set)
        )
        await asyncio.wait([running])
        error = running.exception()
        if error is None:
            return
        # A storage error describes the database or the disk. Another one may
        # quote what the library holds.
        cause = (
            str(error)
            if isinstance(error, errors.StorageError)
            else type(error).__name__
        )
        _LOGGER.warning("%s: %s", self._failure, cause)

    async def _repeat(self) -> None:
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stop.wait(), SECONDS)
            if self._stop.is_set():
                return
            await self._run_once()

    async def __aenter__(self) -> Self:
        """Starts to wait for the first hour.

        Returns:
            Itself.
        """
        self._task = asyncio.create_task(self._repeat())
        return self

    async def __aexit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: types.TracebackType | None,
    ) -> None:
        """Stops, after the work that is running has ended."""
        self._stopping.set()
        self._stop.set()
        if self._task is not None:
            await self._task
