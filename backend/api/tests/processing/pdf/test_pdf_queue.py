"""Tests who gets a converter, and for how long, with controlled time."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
import contextlib
import uuid

import controlled_time
import converter_stand_in
import pytest

from app import api_models
from app import errors
from app.processing.pdf import converters
from app.processing.pdf import dispatcher

_ONE = uuid.UUID(int=1)
_Stand = converter_stand_in.StandIn
_Test = Callable[[converters.Converters, list[_Stand]], Awaitable[None]]


async def _settle() -> None:
    """Lets everything that is ready run, with what the sockets hold."""
    for _ in range(100):
        await asyncio.sleep(0)


async def _pass(seconds: float) -> None:
    loop = asyncio.get_running_loop()
    assert isinstance(loop, controlled_time.Loop)
    await _settle()
    loop.now += seconds
    await _settle()


@contextlib.asynccontextmanager
async def _started(
    count: int,
) -> AsyncIterator[tuple[converters.Converters, list[_Stand]]]:
    with converter_stand_in.Folders(count) as folders:
        async with converters.Converters(folders.paths) as running:
            stand_ins = [_Stand(path) for path in folders.paths]
            try:
                for stand_in in stand_ins:
                    await stand_in.connect()
                await _settle()
                yield running, stand_ins
            finally:
                for stand_in in stand_ins:
                    stand_in.close()


def _run(count: int, test: _Test) -> None:
    async def scenario() -> None:
        async with _started(count) as (running, stand_ins):
            await test(running, stand_ins)

    loop = controlled_time.Loop()
    try:
        loop.run_until_complete(scenario())
    finally:
        loop.close()


def _convert(
    running: converters.Converters, template: int, name: str
) -> asyncio.Task[bytes]:
    return asyncio.create_task(
        running.convert(uuid.UUID(int=template), name.encode())
    )


def _code(task: asyncio.Task[bytes]) -> api_models.ErrorCode | None:
    assert task.done()
    error = task.exception()
    assert isinstance(error, errors.RefusedError)
    return error.code


async def _finish(stand_in: _Stand) -> bytes:
    """Reads a document and answers it.

    Returns:
        The document.
    """
    document = await stand_in.read_document()
    await stand_in.answer(b"%PDF-" + document)
    await _settle()
    return document


def test_one_template_leaves_a_converter_for_others() -> None:
    """Checks that with two converters one template uses one."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        first = _convert(running, 1, "first")
        second = _convert(running, 1, "second")
        await _settle()
        assert await stand_ins[0].read_document() == b"first"

        other = _convert(running, 2, "other")
        assert await stand_ins[1].read_document() == b"other"

        # A free converter does not take a second one of the first template.
        await stand_ins[1].answer()
        await _settle()
        assert not second.done()
        await stand_ins[0].answer()
        await _settle()
        assert first.done()
        assert other.done()

    _run(2, scenario)


def test_one_template_uses_at_most_two_of_four_converters() -> None:
    """Checks the limit when there are many."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        tasks = [_convert(running, 1, str(number)) for number in range(3)]
        await _settle()
        others = [_convert(running, 2, "a"), _convert(running, 2, "b")]
        await _settle()

        documents = [await stand_in.read_document() for stand_in in stand_ins]

        assert sorted(documents) == [b"0", b"1", b"a", b"b"]
        for task in (*tasks, *others):
            task.cancel()

    _run(4, scenario)


def test_gives_converters_in_the_order_of_arrival() -> None:
    """Checks the queue of one template."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        for name in ("0", "1", "2", "3"):
            _convert(running, 1, name)
            await _settle()

        order = [await _finish(stand_ins[0]) for _ in range(4)]

        assert order == [b"0", b"1", b"2", b"3"]

    _run(1, scenario)


def test_waits_ten_seconds_for_a_converter() -> None:
    """Checks the limit of the wait."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        busy = _convert(running, 1, "busy")
        waiting = _convert(running, 1, "waiting")
        await _pass(9.9)
        assert not waiting.done()
        await _pass(0.2)

        assert _code(waiting) == api_models.ErrorCode.SERVER_BUSY
        await _finish(stand_ins[0])
        assert busy.done()

    _run(1, scenario)


def test_at_most_fifty_wait() -> None:
    """Checks that the next one is refused at once."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        del stand_ins  # The first request keeps the only converter.
        _convert(running, 1, "busy")
        waiting = [_convert(running, 1, "w") for _ in range(50)]
        await _settle()
        assert not any(task.done() for task in waiting)

        refused = _convert(running, 1, "one too many")
        await _settle()

        assert _code(refused) == api_models.ErrorCode.SERVER_BUSY
        assert not any(task.done() for task in waiting)
        for task in waiting:
            task.cancel()

    _run(1, scenario)


def test_bounds_the_memory_of_waiting_documents() -> None:
    """Checks that large documents cannot pile up."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        del stand_ins  # The first request keeps the only converter.
        _convert(running, 1, "busy")
        large = b"x" * (20 * 1024 * 1024)
        waiting = [
            asyncio.create_task(running.convert(uuid.UUID(int=1), large))
            for _ in range(6)
        ]
        await _settle()

        refused = [task for task in waiting if task.done()]

        assert len(refused) == 1
        assert _code(refused[0]) == api_models.ErrorCode.SERVER_BUSY
        for task in waiting:
            task.cancel()

    _run(1, scenario)


def test_a_request_that_leaves_while_waiting_takes_no_converter() -> None:
    """Checks that its document is never sent."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        _convert(running, 1, "busy")
        leaving = _convert(running, 1, "leaving")
        staying = _convert(running, 1, "staying")
        await _settle()
        leaving.cancel()
        await _settle()

        assert await _finish(stand_ins[0]) == b"busy"
        assert await _finish(stand_ins[0]) == b"staying"
        assert staying.done()

    _run(1, scenario)


def _with_a_waiting_request(
    test: Callable[
        [dispatcher.Dispatcher[str], asyncio.Task[str]], Awaitable[None]
    ],
) -> None:
    """Runs a test while one request waits for the only converter."""

    async def scenario() -> None:
        turns = dispatcher.Dispatcher[str]()
        turns.join("converter")
        deadline = asyncio.get_running_loop().time() + 10
        waiting = asyncio.create_task(turns.take(_ONE, deadline))
        await _settle()
        await test(turns, waiting)

    loop = controlled_time.Loop()
    try:
        loop.run_until_complete(scenario())
    finally:
        loop.close()


async def _next_gets(turns: dispatcher.Dispatcher[str]) -> str:
    deadline = asyncio.get_running_loop().time() + 10
    request = asyncio.create_task(turns.take(_ONE, deadline))
    await _settle()
    assert request.done()
    return request.result()


def test_a_converter_given_to_a_request_that_leaves_is_not_lost() -> None:
    """Checks leaving at the moment a converter is given."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        turns.offer("converter")
        waiting.cancel()
        await _settle()

        assert await _next_gets(turns) == "converter"

    _with_a_waiting_request(scenario)


def test_the_wait_ending_as_a_converter_frees_loses_none() -> None:
    """Checks the ten seconds ending at that moment."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        loop = asyncio.get_running_loop()
        assert isinstance(loop, controlled_time.Loop)
        loop.now += 10
        turns.offer("converter")
        await _settle()

        # It has the converter, or else the next request gets it.
        if waiting.exception() is None:
            assert waiting.result() == "converter"
        else:
            assert await _next_gets(turns) == "converter"

    _with_a_waiting_request(scenario)


def test_a_converter_that_ended_is_not_given_back() -> None:
    """Checks a request that leaves as its converter ends."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        turns.offer("converter")
        turns.leave("converter")
        waiting.cancel()
        await _settle()
        turns.join("next")
        turns.offer("next")

        assert await _next_gets(turns) == "next"

    _with_a_waiting_request(scenario)


def test_a_request_that_had_a_converter_goes_first() -> None:
    """Checks one whose document did not reach the converter."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        deadline = asyncio.get_running_loop().time() + 10
        again = asyncio.create_task(turns.take(_ONE, deadline, again=True))
        await _settle()
        turns.offer("converter")
        await _settle()

        assert again.done()
        assert not waiting.done()
        waiting.cancel()

    _with_a_waiting_request(scenario)


@pytest.mark.parametrize("limit", ["PLACES", "WAITING_BYTES"])
def test_a_request_that_had_a_converter_waits_though_the_queue_is_full(
    monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    """Checks that neither limit of the queue refuses it."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        monkeypatch.setattr(dispatcher, limit, 0)
        deadline = asyncio.get_running_loop().time() + 10
        again = asyncio.create_task(
            turns.take(_ONE, deadline, size=1, again=True)
        )
        await _settle()

        assert not again.done()
        again.cancel()
        waiting.cancel()

    _with_a_waiting_request(scenario)


def test_a_request_that_leaves_frees_its_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the next large document can wait."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        monkeypatch.setattr(dispatcher, "WAITING_BYTES", 10)
        deadline = asyncio.get_running_loop().time() + 10
        leaving = asyncio.create_task(turns.take(_ONE, deadline, size=10))
        await _settle()
        leaving.cancel()
        await _settle()

        following = asyncio.create_task(turns.take(_ONE, deadline, size=10))
        await _settle()

        assert not following.done()
        following.cancel()
        waiting.cancel()

    _with_a_waiting_request(scenario)


def test_a_request_that_gets_a_converter_frees_its_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the next large document can wait."""

    async def scenario(
        turns: dispatcher.Dispatcher[str], waiting: asyncio.Task[str]
    ) -> None:
        monkeypatch.setattr(dispatcher, "WAITING_BYTES", 10)
        deadline = asyncio.get_running_loop().time() + 10
        turns.offer("converter")
        await waiting
        large = asyncio.create_task(turns.take(_ONE, deadline, size=10))
        await _settle()
        turns.finished(_ONE)
        turns.offer("converter")
        await large

        following = asyncio.create_task(turns.take(_ONE, deadline, size=10))
        await _settle()

        assert not following.done()
        following.cancel()

    _with_a_waiting_request(scenario)


def test_says_that_there_is_no_converter_once_the_last_one_has_left() -> None:
    """Checks a request that was waiting for it."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        busy = _convert(running, 1, "busy")
        waiting = _convert(running, 1, "waiting")
        await _settle()
        stand_ins[0].close()
        await _pass(10.1)

        assert _code(busy) == api_models.ErrorCode.CONVERSION_FAILED
        assert _code(waiting) == api_models.ErrorCode.CONVERTER_UNAVAILABLE

    _run(1, scenario)


def test_closes_a_converter_that_does_not_take_the_document() -> None:
    """Checks the five seconds of sending."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        del stand_ins  # It reads nothing.
        large = b"x" * (20 * 1024 * 1024)
        task = asyncio.create_task(running.convert(_ONE, large))
        await _pass(4.9)
        assert running.available
        await _pass(0.2)

        assert not running.available
        task.cancel()

    _run(1, scenario)


def test_closes_a_converter_that_never_says_ready() -> None:
    """Checks the five seconds after connecting."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        stand_ins[0].close()
        await _pass(1)
        await stand_ins[0].connect(ready=False)
        await _pass(4.9)
        assert not running.available
        await _pass(0.2)

        assert await stand_ins[0].app_hung_up()

    _run(1, scenario)


def test_closes_a_converter_that_takes_too_long() -> None:
    """Checks the time from sending to the last byte."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        task = _convert(running, 1, "slow")
        await stand_ins[0].read_document()
        await _pass(24.9)
        assert not task.done()
        await _pass(0.2)

        assert _code(task) == api_models.ErrorCode.CONVERSION_FAILED
        assert await stand_ins[0].app_hung_up()

    _run(1, scenario)


def test_closes_a_converter_that_is_not_ready_after_its_answer() -> None:
    """Checks the five seconds after an answer."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        task = _convert(running, 1, "one")
        await stand_ins[0].read_document()
        await stand_ins[0].send(b"failed\n")
        await _pass(5.1)

        assert task.done()
        assert await stand_ins[0].app_hung_up()

    _run(1, scenario)


def test_download_during_cleanup() -> None:
    """A download waits for ready even after the blank PDF arrived."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        stand = stand_ins[0]
        blank = asyncio.create_task(running.prepare(_ONE, b"blank"))
        assert await stand.read_document() == b"blank"
        await stand.send(b"done 6\n%PDF-x")
        await _settle()
        download = _convert(running, 1, "download")
        await _settle()
        assert not download.done()
        assert not blank.done()
        await stand.send(b"ready\n")
        assert await _finish(stand) == b"download"
        assert await blank == b"%PDF-x"
        assert await download == b"%PDF-download"

    _run(1, scenario)


def test_no_converter_pauses_preparation() -> None:
    """Preparation never queues while offline."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        assert not stand_ins
        assert not running.spare(_ONE)
        assert await running.prepare(_ONE, b"blank") is None

    _run(0, scenario)


def test_blank_yields_template_limit() -> None:
    """Two downloads reclaim their template's turns even with idle peers."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        blank = asyncio.create_task(running.prepare(_ONE, b"blank"))
        assert await stand_ins[0].read_document() == b"blank"
        first = _convert(running, 1, "first")
        assert await stand_ins[1].read_document() == b"first"
        second = _convert(running, 1, "second")
        assert await stand_ins[0].read_line() == b"stop"
        assert await running.prepare(uuid.UUID(int=2), b"retry") is None
        await stand_ins[0].fail()
        assert await blank is None
        assert await _finish(stand_ins[2]) == b"second"
        await stand_ins[1].answer()
        assert await first == converter_stand_in.PDF
        assert await second == b"%PDF-second"

    _run(4, scenario)


def test_preparation_pauses_on_disconnect() -> None:
    """An outage does not spend another attempt."""

    async def scenario(
        running: converters.Converters, stand_ins: list[_Stand]
    ) -> None:
        blank = asyncio.create_task(running.prepare(_ONE, b"blank"))
        assert await stand_ins[0].read_document() == b"blank"
        stand_ins[0].close()
        assert await blank is None

    _run(1, scenario)
