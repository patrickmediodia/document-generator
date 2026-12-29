"""Gives an upload its place, its file and its turn."""

from collections.abc import AsyncIterator
import contextlib

import fastapi

from app import api_models
from app.processing import uploads
from app.processing import work_queue

_BUSY = (
    api_models.ErrorCode.SERVER_BUSY,
    "Many files are being checked just now. Try again in a minute.",
)
_TOO_SLOW = "The upload took too long to arrive. Try again."


class UploadQueue:
    """Receives uploads, and lets a few through at a time."""

    def __init__(self, queue: work_queue.WorkQueue) -> None:
        """Sets the queue that uploads wait in.

        Args:
            queue: Gives the places and turns.
        """
        self._queue = queue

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
        with self._queue.place():
            async with uploads.body_limit(_TOO_SLOW):
                content = await uploads.read(request)
            async with self._queue.turn(request):
                yield content


def create() -> UploadQueue:
    """Creates the queue of uploads.

    Returns:
        The queue, with every place and turn free.
    """
    return UploadQueue(
        work_queue.WorkQueue(
            at_once=2, places=16, wait_seconds=10.0, busy=_BUSY
        )
    )
