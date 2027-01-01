"""Tests how uploads and fillings take turns."""

import asyncio
from collections.abc import Awaitable, Callable, Collection
import contextlib
import json
import pathlib
import threading
import uuid

from anyio import to_thread
import apps
import bins
import controlled_time
import fastapi
from fastapi import testclient
import pytest
from starlette import types

from app import api_models
from app import config
from app.processing import checking
from app.processing import document_maker
from app.processing import uploads
from app.processing import work_queue
from app.web import dependencies
from app.word import results

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_RESULT = results.Accepted(
    fields=[
        api_models.TemplateField.model_validate(
            {"id": "a", "label": "A", "occurrences": 1, "type": "text"}
        )
    ],
    notices=[],
)


async def _settle(blocked: Collection[object] = ()) -> None:
    """Lets everything that is ready run, and FastAPI's threads finish.

    Args:
        blocked: One item for each thread that the test keeps waiting.
    """
    # FastAPI runs every dependency that is not async in one of these threads.
    threads = to_thread.current_default_thread_limiter()
    quiet_turns = 0
    while quiet_turns < 100:
        await asyncio.sleep(0)
        busy = threads.borrowed_tokens > len(blocked)
        quiet_turns = 0 if busy else quiet_turns + 1


async def _pass(seconds: float) -> None:
    loop = asyncio.get_running_loop()
    assert isinstance(loop, controlled_time.Loop)
    await _settle()
    loop.now += seconds
    await _settle()


class _Programs:
    """Accepts a document when the test lets it."""

    def __init__(self) -> None:
        self.started: list[bytes] = []
        self.running: set[bytes] = set()
        self._gates: dict[bytes, asyncio.Event] = {}
        self.held: set[bytes] = set()
        # One gate for each filling that has started, if they are held.
        self.hold_fillings = False
        self.fillings: list[asyncio.Event] = []

    async def check(self, content: bytes) -> results.Accepted:
        """Records the start of a check and waits if the document is held.

        Returns:
            One field.
        """
        self.started.append(content)
        self.running.add(content)
        gate = self._gates.setdefault(content, asyncio.Event())
        if content in self.held:
            await gate.wait()
        self.running.discard(content)
        return _RESULT

    def remember(
        self, identifier: uuid.UUID, sha256: str, scan: results.Accepted
    ) -> None:
        """Leaves all filling gates in place."""

    def finish(self, content: bytes) -> None:
        """Lets a held check end."""
        self._gates[content].set()

    async def find_fields(self, source: checking.Source) -> results.Accepted:
        """Records the start of a filling and waits if fillings are held.

        Returns:
            One field.
        """
        del source
        gate = asyncio.Event()
        self.fillings.append(gate)
        if self.hold_fillings:
            await gate.wait()
        return _RESULT

    async def fill(self, content: bytes, written: object) -> bytes:
        """Stands for the filled document.

        Returns:
            The template's own file.
        """
        del written
        return content


class _Upload:
    """One upload whose body arrives when the test says."""

    def __init__(
        self,
        application: fastapi.FastAPI,
        state: dict[str, object],
        content_type: str = DOCX,
        path: str = "/api/templates",
    ) -> None:
        self.status = 0
        self.headers: dict[str, str] = {}
        self.read = 0
        self.message = ""
        self._body = bytearray()
        self._messages: asyncio.Queue[types.Message] = asyncio.Queue()
        scope: types.Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "root_path": "",
            "query_string": b"filename=a.docx",
            "headers": [
                (b"host", b"localhost"),
                (b"content-type", content_type.encode()),
                # A request with a body says so.
                (b"transfer-encoding", b"chunked"),
            ],
            "client": ("127.0.0.1", 1),
            "server": ("127.0.0.1", 8000),
            "state": dict(state),
        }

        async def run() -> None:
            await application(scope, self._receive, self._send)

        self.task = asyncio.create_task(run())

    async def _receive(self) -> types.Message:
        message = await self._messages.get()
        self.read += 1
        return message

    async def _send(self, message: types.Message) -> None:
        if message["type"] == "http.response.start":
            self.status = message["status"]
            self.headers = {
                name.decode(): value.decode()
                for name, value in message["headers"]
            }
        else:
            self._body.extend(message.get("body", b""))

    def send(self, chunk: bytes, more: bool = False) -> None:
        """Sends part of the body, or all of it."""
        self._messages.put_nowait(
            {"type": "http.request", "body": chunk, "more_body": more}
        )

    def disconnect(self) -> None:
        """Ends the connection."""
        self._messages.put_nowait({"type": "http.disconnect"})

    async def answer(self) -> tuple[int, str]:
        """Waits for the response.

        Returns:
            The status and the error code, or an empty string.
        """
        await self.task
        # A document that was made is not JSON.
        is_json = self.headers.get("content-type") == "application/json"
        payload: object = json.loads(self._body) if is_json else {}
        assert isinstance(payload, dict)
        self.message = str(payload.get("message", ""))
        return self.status, str(payload.get("code", ""))


class _App:
    """A started application and its document programs."""

    def __init__(
        self,
        application: fastapi.FastAPI,
        state: dict[str, object],
        programs: _Programs,
    ) -> None:
        self.application = application
        self.state = state
        self.programs = programs

    def upload(
        self, content_type: str = DOCX, path: str = "/api/templates"
    ) -> _Upload:
        """Starts a request.

        Returns:
            The upload, with no body sent yet.
        """
        return _Upload(self.application, self.state, content_type, path)

    async def send(
        self, content: bytes, blocked: Collection[object] = ()
    ) -> _Upload:
        """Starts a request and sends its whole body.

        Args:
            content: The body.
            blocked: One item for each thread that the test keeps waiting.

        Returns:
            The upload.
        """
        upload = self.upload()
        upload.send(content)
        await _settle(blocked)
        return upload

    async def template(self) -> str:
        """Stores a template to make documents from.

        Returns:
            Its ID.
        """
        assert await (await self.send(b"template")).answer() == (201, "")
        return str((await self._summaries())[0].id)

    async def fill(self, template: str) -> _Upload:
        """Asks for a document, with every answer left blank.

        Returns:
            The request, with its body sent.
        """
        path = f"/api/templates/{template}/documents"
        request = self.upload("application/json", path)
        request.send(b'{"format":"word","answers": {}}')
        await _settle()
        return request

    async def _summaries(self) -> list[api_models.TemplateSummary]:
        store = dependencies.get_store(
            self.application.dependency_overrides[dependencies.get_settings](),
            config.read_library_limit(),
        )
        return await asyncio.to_thread(store.summaries)

    async def stored(self) -> int:
        """Counts the templates.

        Returns:
            The count.
        """
        return len(await self._summaries())


def _run(
    directory: pathlib.Path,
    test: Callable[[_App], Awaitable[None]],
) -> None:
    programs = _Programs()
    application = apps.create(directory)
    application.dependency_overrides[dependencies.get_document_programs] = (
        lambda: programs
    )

    async def run() -> None:
        async with application.router.lifespan_context(application) as state:
            await test(_App(application, dict(state or {}), programs))

    with asyncio.Runner(loop_factory=controlled_time.Loop) as runner:
        runner.run(run())


def test_gives_a_body_the_published_time() -> None:
    """Checks the number that the arrival tests count to."""
    assert uploads.BODY_SECONDS == 30


def test_checks_two_at_once_in_the_order_the_bodies_arrived(
    data_directory: pathlib.Path,
) -> None:
    """Checks the turns."""

    async def test(app: _App) -> None:
        contents = [bytes([number]) for number in range(6)]
        app.programs.held.update(contents)
        started = [app.upload() for _ in contents]
        await _settle()
        order = [4, 2, 0, 5, 1, 3]
        for number in order:
            started[number].send(contents[number])
            await _settle()

        assert app.programs.started == [contents[n] for n in order[:2]]

        for count, number in enumerate(order):
            app.programs.finish(contents[number])
            assert await started[number].answer() == (201, "")
            await _settle()
            assert len(app.programs.running) <= 2
            assert app.programs.started == [
                contents[n] for n in order[: min(6, count + 3)]
            ]

    _run(data_directory, test)


def test_takes_sixteen_uploads_from_before_their_bodies_arrive(
    data_directory: pathlib.Path,
) -> None:
    """Checks the seventeenth upload, refused before its body arrives."""

    async def test(app: _App) -> None:
        waiting = [app.upload() for _ in range(16)]
        await _settle()
        extra = app.upload()
        await _settle()
        assert (extra.status, extra.read) == (503, 0)
        assert extra.headers["connection"] == "close"
        extra.send(b"a", more=True)
        extra.send(b"b")

        assert await extra.answer() == (503, "server_busy")
        assert extra.read == 2
        assert not app.programs.started
        assert not await app.stored()

        for number, upload in enumerate(waiting):
            upload.send(bytes([number]))
        for upload in waiting:
            assert await upload.answer() == (201, "")
        later = await app.send(b"y")
        assert await later.answer() == (201, "")

    _run(data_directory, test)


def test_frees_the_place_of_an_upload_that_ends_early(
    data_directory: pathlib.Path,
) -> None:
    """Checks disconnections and refusals."""

    async def test(app: _App) -> None:
        for _ in range(17):
            gone = app.upload()
            gone.disconnect()
            assert (await gone.answer())[0] == 400
            wrong = app.upload("text/plain")
            wrong.send(b"x")
            assert await wrong.answer() == (415, "unsupported_media_type")

        assert await (await app.send(b"a")).answer() == (201, "")

    _run(data_directory, test)


def test_waits_up_to_ten_seconds_for_a_turn(
    data_directory: pathlib.Path,
) -> None:
    """Checks the wait just before and at its limit."""

    async def test(app: _App) -> None:
        busy = [bytes([number]) for number in range(2)]
        app.programs.held.update(busy)
        running = [await app.send(content) for content in busy]
        early = await app.send(b"early")
        await _pass(5)
        late = await app.send(b"late")
        await _pass(4.999)
        assert not early.status

        await _pass(0.001)

        assert await early.answer() == (503, "server_busy")
        assert early.message == (
            "Many files are being checked just now. Try again in a minute."
        )
        assert not late.status
        app.programs.finish(busy[0])
        assert await running[0].answer() == (201, "")
        assert await late.answer() == (201, "")
        assert b"early" not in app.programs.started
        assert await app.stored() == 2
        for content, upload in zip(busy[1:], running[1:], strict=True):
            app.programs.finish(content)
            assert await upload.answer() == (201, "")

    _run(data_directory, test)


async def _assert_all_free(app: _App) -> None:
    """Takes all sixteen places and both turns."""
    contents = [bytes([100 + number]) for number in range(16)]
    app.programs.held.update(contents)
    sent = [await app.send(content) for content in contents]
    assert app.programs.running == set(contents[:2])
    assert not any(upload.status for upload in sent)
    for content, upload in zip(contents, sent, strict=True):
        app.programs.finish(content)
        assert await upload.answer() == (201, "")
        await _settle()


def test_drops_an_upload_whose_sender_left_before_its_turn(
    data_directory: pathlib.Path,
) -> None:
    """Checks that it is neither checked nor stored, and holds nothing."""

    async def test(app: _App) -> None:
        busy = [bytes([number]) for number in range(2)]
        app.programs.held.update(busy)
        running = [await app.send(content) for content in busy]
        gone = await app.send(b"gone")

        gone.disconnect()
        for content, upload in zip(busy, running, strict=True):
            app.programs.finish(content)
            await upload.answer()
        await gone.answer()

        assert b"gone" not in app.programs.started
        assert await app.stored() == 2
        await _assert_all_free(app)

    _run(data_directory, test)


def test_frees_everything_after_a_sender_leaves_during_its_check(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the check ends and gives back its place and turn."""

    async def test(app: _App) -> None:
        app.programs.held.add(b"gone")
        gone = await app.send(b"gone")

        gone.disconnect()
        app.programs.finish(b"gone")

        await gone.answer()
        assert await app.stored() == 1
        await _assert_all_free(app)

    _run(data_directory, test)


def test_keeps_no_turn_for_one_who_stopped_waiting(
    data_directory: pathlib.Path,
) -> None:
    """Checks that both turns come back after waits run out."""

    async def test(app: _App) -> None:
        busy = [bytes([number]) for number in range(2)]
        app.programs.held.update(busy)
        running = [await app.send(content) for content in busy]
        gone = await app.send(b"gone")
        await _pass(10)
        assert await gone.answer() == (503, "server_busy")
        for content, upload in zip(busy, running, strict=True):
            app.programs.finish(content)
            await upload.answer()
        again = [bytes([number]) for number in range(2, 4)]
        app.programs.held.update(again)
        started = [await app.send(content) for content in again]

        assert app.programs.running == set(again)

        for content, upload in zip(again, started, strict=True):
            app.programs.finish(content)
            assert await upload.answer() == (201, "")

    _run(data_directory, test)


def test_gives_a_body_thirty_seconds_to_arrive(
    data_directory: pathlib.Path,
) -> None:
    """Checks the arrival limit, however steadily the body trickles in."""

    async def test(app: _App) -> None:
        slow = app.upload()
        slow.send(b"a", more=True)
        await _pass(29)
        slow.send(b"b", more=True)
        await _pass(0.999)
        assert not slow.status

        await _pass(0.001)

        assert slow.task.done()
        assert await slow.answer() == (503, "server_busy")
        assert slow.message == "The upload took too long to arrive. Try again."
        assert slow.headers["connection"] == "close"
        assert not app.programs.started
        assert not await app.stored()

    _run(data_directory, test)


def test_speaks_of_answers_that_arrive_too_slowly(
    data_directory: pathlib.Path,
) -> None:
    """Checks that a filling is not told of an upload."""

    async def test(app: _App) -> None:
        path = f"/api/templates/{uuid.uuid4()}/documents"
        slow = app.upload("application/json", path)
        slow.send(b"{", more=True)

        await _pass(30)

        assert await slow.answer() == (503, "server_busy")
        assert slow.message == "The answers took too long to arrive. Try again."
        assert slow.headers["connection"] == "close"

    _run(data_directory, test)


def test_gives_a_refused_body_thirty_seconds_too(
    data_directory: pathlib.Path,
) -> None:
    """Checks the limit on taking in a body that was refused unread."""

    async def test(app: _App) -> None:
        refused = app.upload("text/plain")
        await _settle()
        assert refused.status == 415
        refused.send(b"a", more=True)
        await _pass(29)
        refused.send(b"b", more=True)
        await _pass(0.999)
        assert not refused.task.done()

        await _pass(0.001)

        assert refused.task.done()
        assert refused.headers["connection"] == "close"

    _run(data_directory, test)


def test_frees_a_refused_upload_place_before_its_body_arrives(
    data_directory: pathlib.Path,
) -> None:
    """Checks that taking in the rest holds no place."""

    async def test(app: _App) -> None:
        refused = [app.upload("text/plain") for _ in range(16)]
        await _settle()
        assert all(upload.status == 415 for upload in refused)
        assert not any(upload.task.done() for upload in refused)

        await _assert_all_free(app)

        for upload in refused:
            upload.send(b"x")
            await upload.answer()

    _run(data_directory, test)


def test_a_slow_check_holds_up_nobody_else(
    data_directory: pathlib.Path,
) -> None:
    """Checks started, lists and deletions beside one long check."""

    async def test(app: _App) -> None:
        app.programs.held.add(b"slow")
        slow = await app.send(b"slow")
        for number in range(5):
            assert await (await app.send(bytes([number]))).answer() == (201, "")
        store = dependencies.get_store(
            app.application.dependency_overrides[dependencies.get_settings](),
            config.read_library_limit(),
        )
        listed = await asyncio.to_thread(store.summaries)
        assert len(listed) == 5
        assert await asyncio.to_thread(bins.remove, store, listed[0].id)
        assert not slow.status
        app.programs.finish(b"slow")
        assert await slow.answer() == (201, "")

    _run(data_directory, test)


def test_nothing_holds_a_document_before_it_is_accepted(
    data_directory: pathlib.Path,
) -> None:
    """Checks the list and every file while a document is being checked."""
    content = b"Marker4711"

    def written() -> list[pathlib.Path]:
        return [
            path
            for path in data_directory.parent.rglob("*")
            if path.is_file() and content in path.read_bytes()
        ]

    async def test(app: _App) -> None:
        app.programs.held.add(content)
        upload = await app.send(content)

        assert app.programs.started == [content]
        assert not await app.stored()
        assert not written()

        app.programs.finish(content)
        assert await upload.answer() == (201, "")
        # The search does find the document once it is stored.
        assert written()

    _run(data_directory, test)


def test_keeps_the_turn_until_the_template_is_stored(
    data_directory: pathlib.Path,
) -> None:
    """Checks that at most two started write at once."""
    release = threading.Event()
    writing: list[object] = []
    real = asyncio.run(dependencies.get_clock())

    async def test(app: _App) -> None:
        def clock() -> object:
            writing.append(None)
            release.wait(10)
            return real()

        app.application.dependency_overrides[dependencies.get_clock] = lambda: (
            clock
        )
        started = [
            await app.send(bytes([number]), writing) for number in range(3)
        ]

        assert len(app.programs.started) == 2
        assert len(writing) == 2

        release.set()
        for upload in started:
            assert await upload.answer() == (201, "")

    _run(data_directory, test)


def test_a_full_upload_queue_holds_up_no_document(
    data_directory: pathlib.Path,
) -> None:
    """Checks that a document is made while every upload place is taken."""

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.held.update(bytes([number]) for number in range(16))
        uploads_held = [await app.send(bytes([n])) for n in range(16)]

        made = await app.fill(template)

        assert made.status == 200
        for number, upload in enumerate(uploads_held):
            app.programs.finish(bytes([number]))
            await upload.answer()
            await _settle()

    _run(data_directory, test)


def test_fills_ten_at_once_and_holds_sixty(
    data_directory: pathlib.Path,
) -> None:
    """Checks the turns, the places and the longest wait for documents."""

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.hold_fillings = True
        requests = [await app.fill(template) for _ in range(60)]
        assert len(app.programs.fillings) == 10
        assert not any(request.status for request in requests)

        extra = await app.fill(template)

        assert await extra.answer() == (503, "server_busy")
        assert extra.message == (
            "Many documents are being made just now. Try again in a minute."
        )
        # First come, first served.
        for number in range(5):
            app.programs.fillings[number].set()
            await _settle()
            assert [r.status for r in requests[: number + 2]] == [
                *[200] * (number + 1),
                0,
            ]
        await _pass(9.999)
        assert not requests[-1].status
        await _pass(0.001)
        for request in requests[15:]:
            assert await request.answer() == (503, "server_busy")
        for gate in app.programs.fillings[5:]:
            gate.set()
        for request in requests[:15]:
            assert await request.answer() == (200, "")

    _run(data_directory, test)


def test_takes_fills_and_waiting_places_above_the_defaults(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that 14 fill together, 84 are held and all of them finish."""
    monkeypatch.setenv("DOCGEN_ACTIVE_FILLS", "14")
    monkeypatch.setenv("DOCGEN_WAITING_FILLS", "70")

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.hold_fillings = True
        requests = [await app.fill(template) for _ in range(84)]
        assert len(app.programs.fillings) == 14
        assert not any(request.status for request in requests)

        extra = await app.fill(template)

        assert await extra.answer() == (503, "server_busy")
        # Each one that ends lets the next one start filling.
        for number, request in enumerate(requests):
            app.programs.fillings[number].set()
            assert await request.answer() == (200, "")
            await _settle()

    _run(data_directory, test)


def test_a_full_document_queue_holds_up_no_upload(
    data_directory: pathlib.Path,
) -> None:
    """Checks that an upload is checked while every document place is taken."""

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.hold_fillings = True
        held = [await app.fill(template) for _ in range(60)]

        upload = await app.send(b"new")

        assert await upload.answer() == (201, "")
        app.programs.hold_fillings = False
        for gate in app.programs.fillings:
            gate.set()
        for request in held:
            assert await request.answer() == (200, "")

    _run(data_directory, test)


def test_an_upload_whose_sender_leaves_frees_its_place_at_once(
    data_directory: pathlib.Path,
) -> None:
    """Checks the place of one who left, while every turn stays taken."""

    async def test(app: _App) -> None:
        held = [bytes([number]) for number in range(16)]
        app.programs.held.update(held)
        sent = [await app.send(content) for content in held]

        sent[2].disconnect()
        await _settle()

        assert sent[2].task.done()
        next_upload = await app.send(b"next")
        assert not next_upload.status
        # From now on, every check ends as soon as it starts.
        app.programs.held.clear()
        for content in held[:2]:
            app.programs.finish(content)
        for upload in sent:
            await upload.answer()
        assert await next_upload.answer() == (201, "")
        assert held[2] not in app.programs.started

    _run(data_directory, test)


def test_one_who_stops_waiting_for_a_document_frees_the_place_at_once(
    data_directory: pathlib.Path,
) -> None:
    """Checks the place of one who left, while every turn stays taken."""

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.hold_fillings = True
        sent = [await app.fill(template) for _ in range(60)]

        sent[10].disconnect()
        await _settle()

        assert sent[10].task.done()
        next_request = await app.fill(template)
        assert not next_request.status
        app.programs.hold_fillings = False
        for gate in app.programs.fillings:
            gate.set()
        assert await next_request.answer() == (200, "")
        for request in [*sent[:10], *sent[11:]]:
            assert await request.answer() == (200, "")
        # One made no document: that of the one who left.
        assert len(app.programs.fillings) == 60

    _run(data_directory, test)


def test_a_filling_takes_its_place_before_it_waits_for_a_thread(
    client: testclient.TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that answers are not parsed and then left to pile up."""
    # A request that waits for a thread without a place holds its parsed
    # answers, and nothing but the connection limit bounds how many do.
    events: list[str] = []
    run_sync = to_thread.run_sync
    place = work_queue.WorkQueue.place

    async def recorded_thread[*Arguments](
        function: Callable[[*Arguments], object],
        *arguments: *Arguments,
        **options: object,
    ) -> object:
        del options
        events.append("thread")
        return await run_sync(function, *arguments)

    def recorded_place(
        queue: work_queue.WorkQueue,
    ) -> contextlib.AbstractContextManager[None]:
        events.append("place")
        return place(queue)

    monkeypatch.setattr(to_thread, "run_sync", recorded_thread)
    monkeypatch.setattr(work_queue.WorkQueue, "place", recorded_place)

    client.post(
        f"/api/templates/{uuid.uuid4()}/documents",
        json={"format": "word", "answers": {}},
    )

    assert events[0] == "place"


async def receive() -> dict[str, object]:
    """Returns nothing while the client stays connected."""
    await asyncio.Event().wait()
    return {}


def test_download_reclaims_fill_turn() -> None:
    """A download interrupts filling but waits until its process is gone."""

    async def scenario() -> None:
        queue = work_queue.WorkQueue(
            at_once=1, places=1, wait_seconds=10, busy=document_maker.BUSY
        )
        started = asyncio.Event()
        stopping = asyncio.Event()
        ended = asyncio.Event()

        async def fill() -> bytes:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopping.set()
                await ended.wait()
            return b"unreachable"

        async def download() -> None:
            request = fastapi.Request({"type": "http"}, receive)
            async with queue.hold(request):
                assert ended.is_set()

        blank = asyncio.create_task(queue.idle(fill))
        await started.wait()
        job = asyncio.create_task(download())
        try:
            await asyncio.wait_for(stopping.wait(), 1)
            assert not job.done()
        finally:
            ended.set()
        await job
        assert await blank is None

    asyncio.run(scenario())


def test_counts_incomplete_answers_and_releases_on_refusal(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks admission with no waiting places, even before format is known."""
    monkeypatch.setenv("DOCGEN_ACTIVE_FILLS", "1")
    monkeypatch.setenv("DOCGEN_WAITING_FILLS", "0")

    async def test(app: _App) -> None:
        template = await app.template()
        path = f"/api/templates/{template}/documents"
        slow = app.upload("application/json", path)
        slow.send(b"{", more=True)
        await _settle()
        extra = app.upload("application/json", path)
        await _settle()
        assert (extra.status, extra.read) == (503, 0)
        extra.send(b'{"format":"pdf","answers":{}}')
        assert await extra.answer() == (503, "server_busy")
        slow.send(b"}")
        assert await slow.answer() == (422, "invalid_request")
        assert await (await app.fill(template)).answer() == (200, "")

    _run(data_directory, test)


def test_uses_configured_wait_for_a_fill_turn(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that only one waits and the wait expires at one second."""
    monkeypatch.setenv("DOCGEN_ACTIVE_FILLS", "1")
    monkeypatch.setenv("DOCGEN_WAITING_FILLS", "1")
    monkeypatch.setenv("DOCGEN_FILL_WAIT_SECONDS", "1")

    async def test(app: _App) -> None:
        template = await app.template()
        app.programs.hold_fillings = True
        busy = await app.fill(template)
        waiting = await app.fill(template)
        extra = await app.fill(template)
        assert extra.status == 503
        assert await extra.answer() == (503, "server_busy")
        await _pass(0.999)
        assert not waiting.status
        await _pass(0.001)
        assert waiting.task.done()
        assert await waiting.answer() == (503, "server_busy")
        app.programs.fillings[0].set()
        assert await busy.answer() == (200, "")

    _run(data_directory, test)
