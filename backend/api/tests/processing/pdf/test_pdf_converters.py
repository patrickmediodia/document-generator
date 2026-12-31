"""Tests what the app accepts from a converter, over real sockets."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
import contextlib
import errno
import logging
import os
import pathlib
import socket
import stat
import sys
import uuid

import converter_stand_in
import pytest

from app import api_models
from app import errors
from app.processing.pdf import conversation
from app.processing.pdf import converters
from app.processing.pdf import dispatcher
from app.processing.pdf import sockets
from app.processing.pdf import wire

_TEMPLATE = uuid.UUID(int=1)
_DOCUMENT = b"PK invented document"
_Test = Callable[
    [converters.Converters, converter_stand_in.StandIn], Awaitable[None]
]


async def _until(condition: Callable[[], object]) -> None:
    for _ in range(1000):
        if condition():
            return
        await asyncio.sleep(0.005)
    raise AssertionError("It never became so.")


@contextlib.asynccontextmanager
async def _started(
    count: int = 1,
) -> AsyncIterator[
    tuple[converters.Converters, list[converter_stand_in.StandIn]]
]:
    with converter_stand_in.Folders(count) as folders:
        async with converters.Converters(folders.paths) as running:
            stand_ins = [
                converter_stand_in.StandIn(path) for path in folders.paths
            ]
            try:
                yield running, stand_ins
            finally:
                for stand_in in stand_ins:
                    stand_in.close()


def _with_one(test: _Test) -> None:
    async def run() -> None:
        async with _started() as (running, (stand_in,)):
            await stand_in.connect()
            await _until(lambda: running.available)
            await test(running, stand_in)

    asyncio.run(run())


def _convert(
    running: converters.Converters, document: bytes = _DOCUMENT
) -> asyncio.Task[bytes]:
    return asyncio.create_task(running.convert(_TEMPLATE, document))


async def _refusal(task: asyncio.Task[bytes]) -> api_models.ErrorCode:
    with pytest.raises(errors.RefusedError) as refused:
        async with asyncio.timeout(5):
            await task
    return refused.value.code


def test_gives_the_document_and_returns_the_pdf() -> None:
    """Checks one conversion, and a second one on the same connection."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        for document in (b"PK first", b"PK second"):
            task = _convert(running, document)
            assert await stand_in.read_document() == document
            await stand_in.answer(b"%PDF-" + document)
            assert await task == b"%PDF-" + document

    _with_one(scenario)


def test_the_socket_is_open_to_the_app_only() -> None:
    """Checks the rights of the folder and the socket."""

    async def run() -> None:
        with converter_stand_in.Folders(1) as folders:
            folder = folders.paths[0]
            folder.chmod(0o755)
            async with converters.Converters(folders.paths):
                socket_status = (folder / "converter.sock").stat()
                assert stat.S_ISSOCK(socket_status.st_mode)
                assert stat.S_IMODE(socket_status.st_mode) == 0o600
                assert socket_status.st_uid == os.getuid()
                assert stat.S_IMODE(folder.stat().st_mode) == 0o700

    asyncio.run(run())


@pytest.mark.skipif(sys.platform != "linux", reason="Linux backlog")
def test_few_connections_can_wait_to_be_accepted() -> None:
    """Checks that leftovers of a document cannot queue up."""
    with converter_stand_in.Folders(1) as folders:
        listener = sockets.listen(folders.paths[0])
        clients = [socket.socket(socket.AF_UNIX) for _ in range(10)]
        try:
            address = str(folders.paths[0] / "converter.sock")
            for client in clients:
                client.setblocking(False)
            results = [client.connect_ex(address) for client in clients]

            assert 1 <= results.count(0) <= 2
        finally:
            for client in (*clients, listener):
                client.close()


def test_replaces_the_socket_of_an_earlier_run() -> None:
    """Checks that a leftover does not stop the next start."""

    async def run() -> None:
        with converter_stand_in.Folders(1) as folders:
            (folders.paths[0] / "converter.sock").write_bytes(b"left over")
            async with converters.Converters(folders.paths) as running:
                stand_in = await converter_stand_in.StandIn(
                    folders.paths[0]
                ).connect()
                await _until(lambda: running.available)
                stand_in.close()

    asyncio.run(run())


def test_starts_without_a_folder_and_logs_one_line(
    tmp_path: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that a socket that cannot be made leaves the app running."""

    async def run() -> None:
        async with converters.Converters((tmp_path / "missing",)) as running:
            assert not running.available
            task = _convert(running)
            code = await _refusal(task)
            assert code == api_models.ErrorCode.CONVERTER_UNAVAILABLE

    with caplog.at_level(logging.WARNING):
        asyncio.run(run())

    assert len(caplog.records) == 1


def test_accepts_one_connection_for_each_folder() -> None:
    """Checks that a second converter is closed at once."""

    async def run() -> None:
        with converter_stand_in.Folders(1) as folders:
            async with converters.Converters(folders.paths) as running:
                first = converter_stand_in.StandIn(folders.paths[0])
                second = converter_stand_in.StandIn(folders.paths[0])
                await first.connect()
                await _until(lambda: running.available)
                await second.connect(ready=False)
                assert await second.app_hung_up()
                task = _convert(running)
                assert await first.read_document() == _DOCUMENT
                await first.answer()
                assert await task == converter_stand_in.PDF
                first.close()
                second.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    "answer",
    [
        b"finished\n",
        b"done\n",
        b"done -1\n",
        b"done 4\n%PDF",
        b"done 5x\n%PDF-",
        b"done %d\n" % (wire.MAX_PDF_BYTES + 1),
        b"done " + b"0" * 40,
        b"done 9\nNot a PDF",
        b"ready\n",
    ],
    ids=[
        "word",
        "no-length",
        "negative",
        "too-short",
        "not-a-number",
        "one-over",
        "long-line",
        "not-pdf",
        "no-answer",
    ],
)
def test_closes_the_connection_on_a_wrong_answer(answer: bytes) -> None:
    """Checks that nothing but the listed answers is accepted."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running)
        await stand_in.read_document()
        await stand_in.send(answer)

        assert await _refusal(task) == api_models.ErrorCode.CONVERSION_FAILED
        assert await stand_in.app_hung_up()
        assert not running.available

    _with_one(scenario)


def test_accepts_the_largest_pdf() -> None:
    """Checks the size limit itself."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        pdf = b"%PDF-".ljust(wire.MAX_PDF_BYTES, b" ")
        task = _convert(running)
        await stand_in.read_document()
        answering = asyncio.create_task(stand_in.answer(pdf))

        assert await task == pdf
        await answering

    _with_one(scenario)


def test_refuses_a_document_that_is_too_large_to_send() -> None:
    """Checks that a filled file over the limit reaches no converter."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        del stand_in  # Nothing may reach it.
        task = _convert(running, b"x" * (wire.MAX_DOCUMENT_BYTES + 1))
        assert await _refusal(task) == api_models.ErrorCode.CONVERSION_FAILED
        assert running.available

    _with_one(scenario)


def test_a_failed_conversion_keeps_the_converter() -> None:
    """Checks a document that cannot be converted."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running)
        await stand_in.read_document()
        await stand_in.fail()
        assert await _refusal(task) == api_models.ErrorCode.CONVERSION_FAILED

        again = _convert(running)
        await stand_in.read_document()
        await stand_in.answer()
        assert await again == converter_stand_in.PDF

    _with_one(scenario)


@pytest.mark.parametrize("data", [b"x", b"done 9\n%PDF-", b"ready\n"])
def test_closes_a_connection_that_speaks_while_idle(data: bytes) -> None:
    """Checks that nothing is accepted before a document is sent."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        await stand_in.send(data)

        assert await stand_in.app_hung_up()
        assert not running.available
        await _check_pdf_only(running, stand_in)

    _with_one(scenario)


def test_frees_a_converter_that_restarts_while_idle() -> None:
    """Checks that the next request works."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        stand_in.close()
        await _until(lambda: not running.available)
        await stand_in.reconnect()
        await _until(lambda: running.available)

        task = _convert(running)
        await stand_in.read_document()
        await stand_in.answer()
        assert await task == converter_stand_in.PDF

    _with_one(scenario)


def test_a_lost_converter_after_the_document_fails_the_request() -> None:
    """Checks that a document is not sent twice."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running)
        await stand_in.read_document()
        stand_in.close()

        assert await _refusal(task) == api_models.ErrorCode.CONVERSION_FAILED
        await stand_in.reconnect()
        await _until(lambda: running.spare(_TEMPLATE))
        assert running.spare(_TEMPLATE, picture=True)

    _with_one(scenario)


def test_a_converter_lost_while_the_document_is_sent_passes_it_on() -> None:
    """Checks that the request goes back to the queue."""

    async def run() -> None:
        async with _started(2) as (running, stand_ins):
            first, second = stand_ins
            await first.connect()
            await _until(lambda: running.available)
            # Far more than a socket holds, so sending cannot finish.
            document = b"x" * wire.MAX_DOCUMENT_BYTES
            task = _convert(running, document)
            assert await first.read_line() == b"convert %d" % len(document)
            await second.connect()
            first.close()

            assert await second.read_document() == document
            await second.answer()
            assert await task == converter_stand_in.PDF

    asyncio.run(run())


def test_stops_the_conversion_when_the_request_is_cancelled() -> None:
    """Checks that the result is dropped and the next request works."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running, b"PK mine")
        await stand_in.read_document()
        task.cancel()
        assert await stand_in.read_line() == b"stop"
        # The PDF was already on its way.
        await stand_in.answer(b"%PDF-for the one who left")

        again = _convert(running, b"PK theirs")
        assert await stand_in.read_document() == b"PK theirs"
        await stand_in.answer(b"%PDF-theirs")
        assert await again == b"%PDF-theirs"

    _with_one(scenario)


def test_the_log_holds_nothing_of_a_document(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks every way a conversion can fail."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running, b"PK Marmalade")
        await stand_in.read_document()
        await stand_in.send(b"Marmalade\n")
        await _refusal(task)

    with caplog.at_level(logging.DEBUG):
        _with_one(scenario)

    assert "Marmalade" not in caplog.text


# What a taken-over converter can do: connect again and again, and hang up.
_FLOOD = """
import socket, sys, time
end = time.monotonic() + 5
while time.monotonic() < end:
    with socket.socket(socket.AF_UNIX) as connection:
        try:
            connection.connect(sys.argv[1])
        except OSError:
            pass
"""


def test_a_flood_of_connections_leaves_room_for_other_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the app's other work goes on, and the held converter."""
    seconds = 2.0

    async def run() -> None:
        with converter_stand_in.Folders(1) as folders:
            async with converters.Converters(folders.paths) as running:
                stand_in = converter_stand_in.StandIn(folders.paths[0])
                await stand_in.connect()
                await _until(lambda: running.available)
                path = str(folders.paths[0] / "converter.sock")
                floods = [
                    await asyncio.create_subprocess_exec(
                        sys.executable, "-c", _FLOOD, path
                    )
                    for _ in range(4)
                ]
                try:
                    accepted = _count_accepted(monkeypatch)
                    gaps = await _gaps(seconds)
                    taken = len(accepted)
                    task = _convert(running)
                    await stand_in.read_document()
                    await stand_in.answer()
                    assert await task == converter_stand_in.PDF
                finally:
                    for flood in floods:
                        # It ends by itself after a while.
                        with contextlib.suppress(ProcessLookupError):
                            flood.kill()
                        await flood.wait()
                    stand_in.close()
        assert max(gaps) < 0.25
        # The rest after each refusal bounds them, on any computer. Without it,
        # there are thousands.
        assert taken < 2 * seconds / 0.05

    asyncio.run(run())


def _count_accepted(monkeypatch: pytest.MonkeyPatch) -> list[socket.socket]:
    """Notes each connection that the app's loop accepts from now on.

    Returns:
        The connections, as they come.
    """
    loop = asyncio.get_running_loop()
    accept = loop.sock_accept
    accepted: list[socket.socket] = []

    async def note(listener: socket.socket) -> tuple[socket.socket, object]:
        connection, address = await accept(listener)
        accepted.append(connection)
        return connection, address

    monkeypatch.setattr(loop, "sock_accept", note)
    return accepted


async def _gaps(seconds: float) -> list[float]:
    """Does a little work again and again.

    Returns:
        The time that passed before each turn.
    """
    loop = asyncio.get_running_loop()
    gaps: list[float] = []
    started = before = loop.time()
    while before < started + seconds:
        await asyncio.sleep(0.01)
        gaps.append(loop.time() - before)
        before = loop.time()
    return gaps


def test_goes_on_listening_after_an_error_of_accept(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that a folder does not end in silence."""
    monkeypatch.setattr(sockets, "_ACCEPT_RETRY_SECONDS", 0.01)

    async def run() -> None:
        loop = asyncio.get_running_loop()
        accept = loop.sock_accept
        failures = [OSError(errno.EMFILE, "Too many open files")]

        async def failing_once(
            listener: socket.socket,
        ) -> tuple[socket.socket, object]:
            if failures:
                raise failures.pop()
            return await accept(listener)

        monkeypatch.setattr(loop, "sock_accept", failing_once)
        async with _started() as (running, (stand_in,)):
            await stand_in.connect()
            await _until(lambda: running.available)

    with caplog.at_level(logging.WARNING):
        asyncio.run(run())

    assert "Too many open files" in caplog.text


def test_answers_a_document_that_is_lost_as_the_connection_ends() -> None:
    """Checks a shutdown at the moment of the handover."""

    async def run() -> None:
        loop = asyncio.get_running_loop()
        app_side, converter_side = socket.socketpair()
        with app_side, converter_side:
            app_side.setblocking(False)
            turns = dispatcher.Dispatcher[conversation.Conversation]()
            held = asyncio.create_task(
                conversation.Conversation(app_side, turns).hold()
            )
            converter_side.sendall(b"ready\n")
            taken = await turns.take(_TEMPLATE, loop.time() + 5)
            request = asyncio.create_task(taken.convert(_TEMPLATE, _DOCUMENT))
            await asyncio.sleep(0)
            held.cancel()

            with pytest.raises(conversation.NotSentError):
                async with asyncio.timeout(5):
                    await request
            # The template's count is back, so it gets the next converter.
            turns.join(taken)
            turns.offer(taken)
            assert await turns.take(_TEMPLATE, loop.time()) is taken

    asyncio.run(run())


def test_preparation_yields_until_ready() -> None:
    """A waiting download stops preparation and waits through cleanup."""

    async def scenario(
        running: converters.Converters, stand_in: converter_stand_in.StandIn
    ) -> None:
        blank = asyncio.create_task(running.prepare(_TEMPLATE, b"PK blank"))
        assert await stand_in.read_document() == b"PK blank"
        download = _convert(running)
        assert await stand_in.read_line() == b"stop"
        assert await running.prepare(_TEMPLATE, b"PK retry") is None
        await stand_in.send(b"failed\n")
        assert not blank.done()
        await stand_in.send(b"ready\n")
        assert await stand_in.read_document() == _DOCUMENT
        assert await blank is None
        await stand_in.answer()
        assert await download == converter_stand_in.PDF

    _with_one(scenario)


def test_picture_before_download() -> None:
    """A picture command yields to the next download through cleanup."""

    async def scenario(
        running: converters.Converters, stand: converter_stand_in.StandIn
    ) -> None:
        task = asyncio.create_task(
            running.prepare(_TEMPLATE, b"blank", (396, 512))
        )
        assert await stand.read_line() == b"picture 5 396 512"
        download = _convert(running)
        assert await stand.read_line() == b"blankstop"
        await stand.fail()
        assert await task is None
        assert await stand.read_document() == _DOCUMENT
        await stand.answer()
        assert await download == converter_stand_in.PDF

    _with_one(scenario)


@pytest.mark.parametrize(
    "answer", [b"done 5\n%PDF-", b"picture 131073\n", b"picture 3\nbad", b""]
)
def test_mismatch(answer: bytes) -> None:
    """An old or broken peer can reconnect for PDFs only."""

    async def scenario(
        running: converters.Converters, stand: converter_stand_in.StandIn
    ) -> None:
        task = asyncio.create_task(
            running.prepare(_TEMPLATE, b"blank\n", (396, 512))
        )
        assert await stand.read_line() == b"picture 6 396 512"
        assert await stand.read_line() == b"blank"
        if answer:
            await stand.send(answer)
            assert await stand.app_hung_up()
        else:
            stand.close()
        assert await task is None
        await _check_pdf_only(running, stand)

    _with_one(scenario)


async def _check_pdf_only(
    running: converters.Converters, stand: converter_stand_in.StandIn
) -> None:
    await stand.reconnect()
    await _until(lambda: running.spare(_TEMPLATE))
    assert not running.spare(_TEMPLATE, picture=True)
    assert await running.prepare(_TEMPLATE, b"blank", (396, 512)) is None
    download = _convert(running)
    assert await stand.read_document() == _DOCUMENT
    await stand.answer()
    assert await download == converter_stand_in.PDF


@pytest.mark.parametrize(
    "reply",
    [
        b"picture 3\nbad",
        b"picture " + b"9" * 24 + b"\n",
        b"done 5\n%PDF-picture 3\n",
    ],
    ids=["wrong-answer", "long-answer", "wrong-ready"],
)
def test_unexpected_picture_reply(reply: bytes) -> None:
    """An unsolicited picture cannot be used as a PDF or permit pictures."""

    async def scenario(
        running: converters.Converters, stand: converter_stand_in.StandIn
    ) -> None:
        task = _convert(running)
        assert await stand.read_document() == _DOCUMENT
        await stand.send(reply)
        if reply.startswith(b"done "):
            assert await task == b"%PDF-"
        else:
            assert (
                await _refusal(task) == api_models.ErrorCode.CONVERSION_FAILED
            )
        assert await stand.app_hung_up()
        await _check_pdf_only(running, stand)

    _with_one(scenario)


def test_wrong_greeting_disables_pictures_until_restart() -> None:
    """A bad handshake affects only this folder and this app lifetime."""

    async def run() -> None:
        with converter_stand_in.Folders(2) as folders:
            first, second = map(converter_stand_in.StandIn, folders.paths)
            try:
                async with converters.Converters(folders.paths) as running:
                    await first.connect(ready=False)
                    await first.send(b"picture 3\n")
                    assert await first.app_hung_up()
                    await _check_pdf_only(running, first)
                    await second.connect()
                    await _until(lambda: running.spare(_TEMPLATE, picture=True))
                async with converters.Converters(folders.paths) as restarted:
                    await first.connect()
                    await _until(lambda: restarted.spare(_TEMPLATE))
                    assert restarted.spare(_TEMPLATE, picture=True)
            finally:
                first.close()
                second.close()

    asyncio.run(run())
