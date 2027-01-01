"""Times the running app's queues and conversions without logging inputs."""

import collections
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
import contextlib
import runpy
import time
from unittest import mock

import fastapi

from app import config
from app.processing import work_queue
from app.processing.pdf import conversation
from app.processing.pdf import dispatcher

_pending: collections.Counter[str] = collections.Counter()


@contextlib.contextmanager
def _measure(stage: str) -> Iterator[None]:
    _pending[stage] += 1
    depth = _pending[stage]
    start = time.monotonic()
    try:
        yield
    finally:
        _pending[stage] -= 1
        print("measurement", stage, depth, time.monotonic() - start, flush=True)


_turn = work_queue.WorkQueue.turn


@contextlib.asynccontextmanager
async def _timed_turn(
    queue: work_queue.WorkQueue, request: fastapi.Request
) -> AsyncIterator[None]:
    stage = "fill" if request.url.path.endswith("/documents") else "upload"
    async with contextlib.AsyncExitStack() as stack:
        with _measure(f"{stage}_wait"):
            await stack.enter_async_context(_turn(queue, request))
        with _measure(stage):
            yield


def _timed[R, **P](
    stage: str, call: Callable[P, Awaitable[R]]
) -> Callable[P, Awaitable[R]]:
    async def measured(*args: P.args, **kwargs: P.kwargs) -> R:
        with _measure(stage):
            return await call(*args, **kwargs)

    return measured


if __name__ == "__main__":
    settings = config.read_settings()
    print(
        "capacity settings",
        settings.app_memory_gib,
        settings.active_fills,
        settings.blank_pdf_transfers,
        flush=True,
    )
    with (
        mock.patch.object(work_queue.WorkQueue, "turn", _timed_turn),
        mock.patch.object(
            dispatcher.Dispatcher,
            "take",
            _timed("converter_wait", dispatcher.Dispatcher.take),
        ),
        mock.patch.object(
            conversation.Conversation,
            "convert",
            _timed("convert", conversation.Conversation.convert),
        ),
    ):
        runpy.run_module("uvicorn", run_name="__main__")
