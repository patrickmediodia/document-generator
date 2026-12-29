"""Tests what happens when a turn comes just as its wait ends otherwise."""

import asyncio
from collections.abc import Callable

import controlled_time
import pytest
import queue_uploads

from app import api_models
from app.processing import upload_queue
from app.processing import work_queue

_WAIT_SECONDS = 10.0
_PLACES = 3


async def _settle() -> None:
    for _ in range(20):
        await asyncio.sleep(0)


def _leave(upload: queue_uploads.Upload) -> None:
    upload.disconnect()


def _cancel(upload: queue_uploads.Upload) -> None:
    upload.task.cancel()


def _run_out(upload: queue_uploads.Upload) -> None:
    del upload
    loop = asyncio.get_running_loop()
    assert isinstance(loop, controlled_time.Loop)
    loop.now += _WAIT_SECONDS


async def _assert_all_free(queue: upload_queue.UploadQueue) -> None:
    """Fills every place and the one turn, and one upload more."""
    entered: list[queue_uploads.Upload] = []
    later = [queue_uploads.Upload(queue, entered) for _ in range(_PLACES + 1)]
    for upload in later:
        await _settle()
        if upload.holds_place():
            upload.send()
    await _settle()
    assert [upload.stage for upload in later] == [
        "checking",
        "waiting",
        "waiting",
        "refused",
    ]
    for upload in later:
        upload.task.cancel()
    await _settle()


@pytest.mark.parametrize(
    "ending",
    [_leave, _cancel, _run_out],
    ids=["leaves", "is-cancelled", "waits-too-long"],
)
# How many turns of the event loop pass between the two.
@pytest.mark.parametrize("apart", range(6))
@pytest.mark.parametrize("turn_first", [True, False])
def test_loses_no_turn_or_place(
    ending: Callable[[queue_uploads.Upload], None],
    apart: int,
    turn_first: bool,
) -> None:
    """Checks that everything is free again, whichever comes first."""

    async def scenario() -> None:
        queue = upload_queue.UploadQueue(
            work_queue.WorkQueue(
                at_once=1,
                places=_PLACES,
                wait_seconds=_WAIT_SECONDS,
                busy=(api_models.ErrorCode.SERVER_BUSY, "Busy."),
            )
        )
        entered: list[queue_uploads.Upload] = []
        first = queue_uploads.Upload(queue, entered)
        waiter = queue_uploads.Upload(queue, entered)
        for upload in (first, waiter):
            await _settle()
            upload.send()
        await _settle()
        assert (first.stage, waiter.stage) == ("checking", "waiting")

        events: list[Callable[[], None]] = [
            first.end_check,
            lambda: ending(waiter),
        ]
        if not turn_first:
            events.reverse()
        events[0]()
        for _ in range(apart):
            await asyncio.sleep(0)
        events[1]()
        await _settle()
        waiter.end_check()
        await _settle()

        assert waiter.stage in ("ended", "left", "refused")
        # One who left before the turn came is not checked.
        assert turn_first or not waiter.checked_after_leaving
        await _assert_all_free(queue)
        # Nothing is left reading a request, so no watcher task runs on.
        assert asyncio.all_tasks() == {asyncio.current_task()}

    with asyncio.Runner(loop_factory=controlled_time.Loop) as runner:
        runner.run(scenario())
