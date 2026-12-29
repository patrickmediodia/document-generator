"""One upload to the queue, which a test sends, checks and drops at will."""

import asyncio

import fastapi
from starlette import requests
from starlette import types

from app import errors
from app.processing import upload_queue
from app.word import media_types


class Upload:
    """A request on its way through `UploadQueue.admit`.

    Its stage is "sending" until the whole body is sent, then "waiting",
    "checking" and at last "ended", "refused" or "left".
    """

    def __init__(
        self, queue: upload_queue.UploadQueue, entered: list[Upload]
    ) -> None:
        """Starts the request, with no body yet.

        Args:
            queue: The queue to go through.
            entered: Takes each upload as its check starts.
        """
        self.stage = "sending"
        self.sent_at = 0.0
        self.started_at = asyncio.get_running_loop().time()
        # The sender left before the check could start.
        self.gone = False
        self.checked_after_leaving = False
        self._entered = entered
        self._checked = asyncio.Event()
        self._messages: asyncio.Queue[types.Message] = asyncio.Queue()
        content_type = next(iter(media_types.FILES)).encode()
        request = fastapi.Request(
            {
                "type": "http",
                "method": "POST",
                "headers": [(b"content-type", content_type)],
            },
            self._messages.get,
        )
        self.task = asyncio.create_task(self._run(queue, request))

    async def _run(
        self, queue: upload_queue.UploadQueue, request: fastapi.Request
    ) -> None:
        try:
            async with queue.admit(request):
                self.stage = "checking"
                self.checked_after_leaving = self.gone
                self._entered.append(self)
                await self._checked.wait()
            self.stage = "ended"
        except errors.RefusedError:
            self.stage = "refused"
        except requests.ClientDisconnect, asyncio.CancelledError:
            self.stage = "left"

    def holds_place(self) -> bool:
        """Checks whether the upload is still under way.

        Returns:
            True until it has ended.
        """
        return self.stage in ("sending", "waiting", "checking")

    def send(self) -> None:
        """Sends the whole body."""
        self.stage = "waiting"
        self.sent_at = asyncio.get_running_loop().time()
        self._messages.put_nowait({"type": "http.request", "body": b"x"})

    def disconnect(self) -> None:
        """The sender closes the connection."""
        self.gone = self.stage in ("sending", "waiting")
        self._messages.put_nowait({"type": "http.disconnect"})

    def end_check(self) -> None:
        """Lets the check end."""
        self._checked.set()
