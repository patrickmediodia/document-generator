"""Tests making a PDF over HTTP, with real filling and a stand-in converter."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
import contextlib
import dataclasses
import hashlib
import json
import logging
import pathlib
import uuid

import apps
import converter_stand_in
import documents
import fastapi
import filled
import pytest
from starlette import types
import stores

from app import config
from app.processing import document_maker
from app.processing import work_queue
from app.processing.pdf import conversation
from app.processing.pdf import making
from app.web import dependencies

_WORD_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_LETTER = documents.docx(documents.paragraph("Dear {{name}}, \u2611"))
_ANSWERS = json.dumps({"answers": {"name:name": "Marmalade"}}).encode()


@dataclasses.dataclass
class _Answer:
    status: int
    headers: dict[str, str]
    body: bytes

    def code(self) -> str:
        payload: object = json.loads(self.body)
        assert isinstance(payload, dict)
        return str(payload["code"])


class _App:
    """A started application, and one converter folder beside it."""

    def __init__(
        self,
        application: fastapi.FastAPI,
        state: dict[str, object],
        folder: pathlib.Path,
    ) -> None:
        self._application = application
        self._state = state
        self.converter = converter_stand_in.StandIn(folder)

    async def post(
        self,
        path: str,
        body: bytes | None,
        content_type: str = "application/json",
        *,
        origin: str | None = None,
        leaves: asyncio.Event | None = None,
    ) -> _Answer:
        """Sends a request whose client stays until told to leave.

        Without a body, it is a DELETE.

        Returns:
            What the client was answered.
        """
        path, _, query = path.partition("?")
        headers = {"host": "localhost", "content-type": content_type}
        if origin is not None:
            headers["origin"] = origin
        scope: types.Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "DELETE" if body is None else "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "root_path": "",
            "query_string": query.encode(),
            "headers": [
                (name.encode(), value.encode())
                for name, value in headers.items()
            ],
            "client": ("127.0.0.1", 1),
            "server": ("127.0.0.1", 8000),
            "state": dict(self._state),
        }
        messages: list[types.Message] = [
            {"type": "http.request", "body": body or b"", "more_body": False}
        ]
        gone = leaves or asyncio.Event()
        answer = _Answer(0, {}, b"")

        async def receive() -> types.Message:
            if messages:
                return messages.pop()
            await gone.wait()
            return {"type": "http.disconnect"}

        async def send(message: types.Message) -> None:
            if message["type"] == "http.response.start":
                answer.status = int(message["status"])
                answer.headers = {
                    name.decode(): value.decode()
                    for name, value in message["headers"]
                }
            else:
                answer.body += message.get("body", b"")

        await self._application(scope, receive, send)
        return answer

    async def delete(self, path: str) -> None:
        """Moves a template to the recycle bin."""
        answer = await self.post(path, None)
        assert answer.status == 204, answer.body

    async def upload(self, content: bytes = _LETTER) -> str:
        """Uploads a document, the letter unless given another.

        Returns:
            The template's ID.
        """
        answer = await self.post(
            "/api/templates?filename=letter.docx", content, _WORD_TYPE
        )
        assert answer.status == 201, answer.body
        payload: object = json.loads(answer.body)
        assert isinstance(payload, dict)
        return str(payload["id"])

    async def connect(self) -> None:
        """Connects the converter, and waits until the app has seen it."""
        await self.converter.connect()
        await asyncio.sleep(0.05)


@contextlib.asynccontextmanager
async def _started(
    directory: pathlib.Path,
    folders: tuple[pathlib.Path, ...],
    documents_queue: work_queue.WorkQueue | None = None,
) -> AsyncIterator[_App]:
    application = apps.create(directory, converter_folders=folders)
    if documents_queue is not None:
        application.dependency_overrides[dependencies.get_document_queue] = (
            lambda: documents_queue
        )
    async with application.router.lifespan_context(application) as state:
        app = _App(application, dict(state or {}), folders[0])
        try:
            yield app
        finally:
            app.converter.close()


def _small_queue(places: int) -> work_queue.WorkQueue:
    return work_queue.WorkQueue(
        at_once=1, places=places, wait_seconds=10.0, busy=document_maker.BUSY
    )


def _run(
    directory: pathlib.Path,
    test: Callable[[_App], Awaitable[None]],
    documents_queue: work_queue.WorkQueue | None = None,
) -> None:
    async def scenario() -> None:
        with converter_stand_in.Folders(1) as folders:
            async with _started(
                directory, folders.paths, documents_queue
            ) as app:
                await test(app)

    asyncio.run(scenario())


def test_returns_the_converted_filled_document(
    data_directory: pathlib.Path,
) -> None:
    """Checks what the converter gets, and the answer's headers."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        request = asyncio.create_task(
            app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)
        )
        document = await app.converter.read_document()
        await app.converter.answer()
        answer = await request

        main = filled.part(document)
        assert filled.paragraphs(main) == ["Dear Marmalade, \u2611"]
        assert "\u2611" in [node.text for node in filled.find(main, ".//w:t")]
        assert (answer.status, answer.body) == (200, converter_stand_in.PDF)
        assert answer.headers["content-type"] == "application/pdf"
        assert answer.headers["cache-control"] == "no-store"
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert "content-security-policy" in answer.headers

    _run(data_directory, scenario)


@pytest.mark.parametrize(
    ("body", "origin", "status", "code"),
    [
        (b'{"answers": {"secret": "x"}}', None, 422, "invalid_answers"),
        (b"{}", None, 422, "invalid_request"),
        (b"x" * (1024 * 1024 + 1), None, 413, "answers_too_large"),
        (_ANSWERS, "http://elsewhere.test", 403, "request_not_allowed"),
    ],
    ids=["answers", "shape", "size", "origin"],
)
def test_refuses_what_a_word_download_refuses(
    data_directory: pathlib.Path,
    body: bytes,
    origin: str | None,
    status: int,
    code: str,
) -> None:
    """Checks that nothing reaches the converter."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()

        answer = await app.post(
            f"/api/templates/{identifier}/pdfs", body, origin=origin
        )

        assert (answer.status, answer.code()) == (status, code)

    _run(data_directory, scenario)


def test_refuses_an_unknown_template(data_directory: pathlib.Path) -> None:
    """Checks the 404."""

    async def scenario(app: _App) -> None:
        await app.connect()

        answer = await app.post(
            f"/api/templates/{uuid.UUID(int=0)}/pdfs", _ANSWERS
        )

        assert (answer.status, answer.code()) == (404, "template_not_found")

    _run(data_directory, scenario)


def test_says_that_the_template_file_is_damaged(
    data_directory: pathlib.Path,
) -> None:
    """Checks the answer that a Word download gets too."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        sha256 = hashlib.sha256(_LETTER).hexdigest()
        stores.file_path(data_directory, sha256).write_bytes(b"other bytes")

        answer = await app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)

        assert (answer.status, answer.code()) == (500, "template_file_damaged")

    _run(data_directory, scenario)


def test_without_a_converter_only_pdfs_fail(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the app works as before."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()

        pdf = await app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)
        word = await app.post(
            f"/api/templates/{identifier}/documents", _ANSWERS
        )

        assert (pdf.status, pdf.code()) == (503, "converter_unavailable")
        assert word.status == 200

    _run(data_directory, scenario)


def test_without_a_converter_says_that_a_template_is_in_the_bin(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the answer is the one a Word download gets."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.delete(f"/api/templates/{identifier}")

        pdf = await app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)
        word = await app.post(
            f"/api/templates/{identifier}/documents", _ANSWERS
        )

        assert (pdf.status, pdf.code()) == (404, "template_in_recycle_bin")
        assert (word.status, word.code()) == (404, "template_in_recycle_bin")

    _run(data_directory, scenario)


def test_without_a_converter_a_full_queue_is_busy(
    data_directory: pathlib.Path,
) -> None:
    """Checks that looking up the template waits in the queue too."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()

        pdf = await app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)

        assert (pdf.status, pdf.code()) == (503, "server_busy")

    _run(data_directory, scenario, _small_queue(places=0))


def test_starts_when_the_sockets_cannot_be_made(
    data_directory: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """Checks that everything except PDF works."""

    async def scenario() -> None:
        folders = (tmp_path / "missing",)
        async with _started(data_directory, folders) as app:
            identifier = await app.upload()
            answer = await app.post(
                f"/api/templates/{identifier}/pdfs", _ANSWERS
            )

        assert (answer.status, answer.code()) == (503, "converter_unavailable")

    asyncio.run(scenario())


def test_says_when_a_document_cannot_be_converted(
    data_directory: pathlib.Path,
) -> None:
    """Checks the code and that no detail is given."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        request = asyncio.create_task(
            app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)
        )
        await app.converter.read_document()
        await app.converter.fail()
        answer = await request

        assert (answer.status, answer.code()) == (422, "conversion_failed")
        assert b"Marmalade" not in answer.body

    _run(data_directory, scenario)


def test_stops_converting_when_the_client_leaves(
    data_directory: pathlib.Path,
) -> None:
    """Checks that asking again at once works."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        path = f"/api/templates/{identifier}/pdfs"
        leaves = asyncio.Event()
        first = asyncio.create_task(app.post(path, _ANSWERS, leaves=leaves))
        await app.converter.read_document()

        leaves.set()
        assert await app.converter.read_line() == b"stop"
        again = asyncio.create_task(app.post(path, _ANSWERS))
        await app.converter.fail()
        await app.converter.read_document()
        await app.converter.answer()

        assert (await first).status == 400
        assert (await again).status == 200

    _run(data_directory, scenario)


def test_a_waiting_pdf_holds_no_place_for_documents(
    data_directory: pathlib.Path,
) -> None:
    """Checks uploads and Word downloads while PDFs wait for a converter."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        path = f"/api/templates/{identifier}"
        converting = asyncio.create_task(app.post(f"{path}/pdfs", _ANSWERS))
        await app.converter.read_document()
        waiting = asyncio.create_task(app.post(f"{path}/pdfs", _ANSWERS))
        # Long enough to fill the second one, which then waits.
        await asyncio.sleep(2)
        assert not waiting.done()

        word = await app.post(f"{path}/documents", _ANSWERS)
        await app.upload(documents.docx(documents.paragraph("{{other}}")))

        assert word.status == 200
        await app.converter.answer()
        await app.converter.read_document()
        await app.converter.answer()
        assert (await converting).status == 200
        assert (await waiting).status == 200

    _run(data_directory, scenario, _small_queue(places=1))


def test_answers_in_time(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks the limit on the whole request.

    The loop's clock is moved past it once the converter has the document, so
    that a slow computer has time to fill it first. It stays short of the
    converter's own limit.
    """
    assert conversation.ANSWER_SECONDS > 21
    monkeypatch.setattr(making, "ANSWER_SECONDS", 20.0)

    async def scenario(app: _App) -> None:
        loop = asyncio.get_running_loop()
        clock = loop.time
        identifier = await app.upload()
        await app.connect()
        request = asyncio.create_task(
            app.post(f"/api/templates/{identifier}/pdfs", _ANSWERS)
        )
        await app.converter.read_document()

        monkeypatch.setattr(loop, "time", lambda: clock() + 21)
        assert await app.converter.read_line() == b"stop"
        answer = await request

        assert (answer.status, answer.code()) == (422, "conversion_failed")

    _run(data_directory, scenario)


def test_the_limit_on_a_request_is_within_a_minute() -> None:
    """Checks the page's patience."""
    assert making.ANSWER_SECONDS < 60


def test_keeps_no_answer_or_pdf(
    data_directory: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks the log and the data folder after a success and a failure."""

    async def scenario(app: _App) -> None:
        identifier = await app.upload()
        await app.connect()
        path = f"/api/templates/{identifier}/pdfs"
        for reply in (b"done 14\n%PDF-Marmaladeready\n", b"Marmalade\n"):
            request = asyncio.create_task(app.post(path, _ANSWERS))
            await app.converter.read_document()
            await app.converter.send(reply)
            await request

    with caplog.at_level(logging.DEBUG):
        _run(data_directory, scenario)

    assert "Marmalade" not in caplog.text
    kept = [path for path in data_directory.rglob("*") if path.is_file()]
    assert kept
    assert not any(b"Marmalade" in path.read_bytes() for path in kept)


@pytest.mark.parametrize(
    ("value", "folders"),
    [
        (None, ()),
        ("", ()),
        ("/run/a:/run/b:", (pathlib.Path("/run/a"), pathlib.Path("/run/b"))),
    ],
)
def test_reads_the_converter_folders(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    folders: tuple[pathlib.Path, ...],
) -> None:
    """Checks the one setting that the number of converters follows from."""
    monkeypatch.delenv("DOCGEN_CONVERTER_FOLDERS", raising=False)
    if value is not None:
        monkeypatch.setenv("DOCGEN_CONVERTER_FOLDERS", value)

    assert config.read_settings().converter_folders == folders


# A placeholder, and a part that the upload check does not let through.
_UNCHECKED = documents.docx(
    documents.paragraph("Dear {{name}}")
    + '<w:altChunk xmlns:r="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships" r:id="r0"/>',
    links=(("image", "a.html"),),
)


_PDF_PICTURE = documents.docx(
    documents.paragraph("Dear {{name}}"),
    parts={"word/a.png": b"%PDF-1.4\n"},
    links=(("image", "a.png"),),
)


@pytest.mark.parametrize("made", ["documents", "pdfs"])
@pytest.mark.parametrize(
    ("content", "remedy"),
    [
        (_UNCHECKED, b"Remove it in Word"),
        (_PDF_PICTURE, b"Replace it with a PNG or JPEG picture in Word"),
    ],
    ids=["imported-file", "pdf-picture"],
)
def test_refuses_to_use_a_stored_template_that_an_upload_would_not_pass(
    data_directory: pathlib.Path, made: str, content: bytes, remedy: bytes
) -> None:
    """Checks that filling and PDF check the stored file again."""

    async def scenario(app: _App) -> None:
        template = stores.template(content)
        stores.store(data_directory).add(template, content)
        await app.connect()

        answer = await app.post(
            f"/api/templates/{template.id}/{made}", _ANSWERS
        )

        assert (answer.status, answer.code()) == (422, "unsafe_content")
        assert remedy in answer.body
        listed = stores.store(data_directory).summaries()
        assert [summary.id for summary in listed] == [template.id]

    _run(data_directory, scenario)


def test_preview_requires_empty_answers(data_directory: pathlib.Path) -> None:
    """Rejects answers and extra properties before conversion."""

    async def scenario(app: _App) -> None:
        path = f"/api/templates/{await app.upload()}/preview"
        for body in [
            b"{}",
            b'{"answers":null}',
            _ANSWERS,
            b'{"answers":{},"extra":1}',
            b'{"answers":[]}',
        ]:
            result = await app.post(path, body)
            assert result.status == 422
            assert result.code() == "invalid_request"

    _run(data_directory, scenario)


def test_preview_blanks_field_defaults(data_directory: pathlib.Path) -> None:
    """Keeps static text and removes the initial value before conversion."""

    async def scenario(app: _App) -> None:
        name = documents.control("<w:text/>", tag="name")
        template = documents.docx(
            "<w:p>" + documents.paragraph_run("Dear ") + name + "</w:p>"
        )
        identifier = await app.upload(template)
        await app.connect()
        request = asyncio.create_task(
            app.post(f"/api/templates/{identifier}/preview", b'{"answers":{}}')
        )
        document = await app.converter.read_document()
        await app.converter.answer()
        answer = await request
        assert filled.paragraphs(filled.part(document)) == ["Dear "]
        assert (answer.status, answer.body) == (200, converter_stand_in.PDF)
        assert answer.headers["content-type"] == "application/pdf"
        assert "content-disposition" not in answer.headers

    _run(data_directory, scenario)
