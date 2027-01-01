"""Tests installation-wide transfer admission, revocation and cleanup."""

import asyncio
from collections.abc import AsyncIterator
import contextlib
import pathlib
from unittest import mock
import uuid

import apps
import converter_stand_in
import documents
import httpx2
import prepared
import pytest
from starlette import types
import stores

from app import api_models
from app.library import gallery
from app.library import gallery_reader
from app.processing import checking
from app.processing.pdf import conversation
from app.web import preview

_PDF = b"%PDF-1.7\n" + bytes(600_000) + b"%%EOF"
_MARKER = {"X-Preview": "1"}


class _Transfer:
    """An ASGI client that stops reading during delivery."""

    def __init__(
        self,
        app: types.ASGIApp,
        path: str,
        interval: str = "",
        *,
        body: bytes = b"",
    ) -> None:
        """Blocks the first body send until released or disconnected."""
        self.blocked = asyncio.Event()
        self.resume = asyncio.Event()
        self.gone = asyncio.Event()
        self.received = bytearray()
        self.headers = httpx2.Headers()
        self.status = 0
        self._started = False
        self._body = body
        headers = [(b"host", b"localhost")]
        if body:
            headers.append((b"content-type", b"application/json"))
        else:
            marker = (
                b"x-thumbnail" if path.endswith("/thumbnail") else b"x-preview"
            )
            headers.append((marker, b"1"))
        if interval:
            headers.append((b"range", interval.encode()))
        scope: types.Scope = {
            "type": "http",
            "scheme": "http",
            "method": "POST" if body else "GET",
            "path": path,
            "query_string": b"",
            "headers": headers,
        }
        self.task = asyncio.ensure_future(app(scope, self._receive, self._send))

    async def _receive(self) -> types.Message:
        if not self._started:
            self._started = True
            return {"type": "http.request", "body": self._body}
        await self.gone.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: types.Message) -> None:
        if message["type"] == "http.response.start":
            self.status = message["status"]
            self.headers = httpx2.Headers(message["headers"])
        else:
            self.received.extend(message["body"])
            self.blocked.set()
            await self.resume.wait()


@contextlib.asynccontextmanager
async def _server(
    directory: pathlib.Path,
) -> AsyncIterator[tuple[types.ASGIApp, httpx2.AsyncClient, list[str]]]:
    store = stores.store(directory)
    store.prepare()
    paths = []
    for text in ("Hello", "Goodbye"):
        source = documents.docx(documents.paragraph(text + " {{name}}"))
        saved = store.add(stores.template(source, text), source)
        paths.append(f"/api/templates/{saved.id}/preview")
    worker = gallery.Gallery(store, directory)
    assert await worker.run_once(prepared.fixed(_PDF)) == 2
    with converter_stand_in.Folders(1) as folders:
        application = apps.create(directory, converter_folders=folders.paths)
        async with application.router.lifespan_context(application) as state:

            async def app(
                scope: types.Scope, receive: types.Receive, send: types.Send
            ) -> None:
                scope["state"] = dict(state or {})
                await application(scope, receive, send)

            transport = httpx2.ASGITransport(app=app)
            async with (
                httpx2.AsyncClient(
                    transport=transport, base_url="http://localhost"
                ) as client,
                asyncio.timeout(20),
            ):
                with converter_stand_in.converting(folders.paths[0]):
                    yield app, client, paths


@pytest.mark.parametrize("limit", [1, 2, 3, 4])
def test_shared_limit(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch, limit: int
) -> None:
    """The limit covers both kinds of sends and leaves checks and fills free."""
    monkeypatch.setenv("DOCGEN_BLANK_PDF_TRANSFERS", str(limit))

    async def scenario() -> None:
        async with _server(data_directory) as (app, client, paths):
            held = [
                _Transfer(
                    app, paths[index % 2], "bytes=0-50" if index % 2 else ""
                )
                for index in range(limit)
            ]
            for index, transfer in enumerate(held):
                await transfer.blocked.wait()
                assert transfer.status == (206 if index % 2 else 200)
            for path, headers in (
                (paths[1], _MARKER),
                (paths[1], {**_MARKER, "range": "bytes=1-"}),
                (
                    paths[1].replace("/preview", "/thumbnail"),
                    {"X-Thumbnail": "1"},
                ),
            ):
                busy = await client.get(path, headers=headers)
                assert busy.status_code == 503
                assert (
                    api_models.ErrorResponse.model_validate_json(
                        busy.content
                    ).code.value
                    == "server_busy"
                )
            check = await client.get(
                paths[0],
                headers={**_MARKER, "X-Preview-Check": held[0].headers["etag"]},
            )
            assert check.status_code == 204
            for choice in ("word", "pdf"):
                result = await client.post(
                    paths[0].replace("/preview", "/documents"),
                    json={"format": choice, "answers": {}},
                )
                assert result.status_code == 200
                assert result.content.startswith(
                    b"PK" if choice == "word" else b"%PDF"
                )
            for transfer in held:
                transfer.resume.set()
                await transfer.task
            assert (await client.get(paths[1], headers=_MARKER)).content == _PDF

    asyncio.run(scenario())


@pytest.mark.parametrize("route", ["preview", "thumbnail"])
def test_abort(
    route: str, data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Disconnect, cancellation, error and timeout all free the only slot."""
    monkeypatch.setenv("DOCGEN_BLANK_PDF_TRANSFERS", "1")

    async def scenario() -> None:
        async with _server(data_directory) as (app, client, paths):
            path = paths[0].replace("/preview", f"/{route}")
            gone = _Transfer(app, path)
            await gone.blocked.wait()
            gone.gone.set()
            await gone.task
            cancelled = _Transfer(app, path)
            await cancelled.blocked.wait()
            assert cancelled.status == 200
            cancelled.task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cancelled.task
            with (
                mock.patch.object(
                    _Transfer, "_send", side_effect=BrokenPipeError
                ),
                pytest.raises(BrokenPipeError),
            ):
                await _Transfer(app, path).task
            with (
                mock.patch.object(preview, "_SEND_SECONDS", 0.5),
                pytest.raises(TimeoutError),
            ):
                slow = _Transfer(app, path)
                await slow.blocked.wait()
                assert slow.status == 200
                await slow.task
            assert (await client.get(paths[1], headers=_MARKER)).content == _PDF

    asyncio.run(scenario())


@pytest.mark.parametrize("route", ["preview", "thumbnail"])
def test_delete_during_transfer(
    data_directory: pathlib.Path, route: str
) -> None:
    """Revocation before headers or after a chunk stops further release."""

    async def scenario() -> None:
        async with _server(data_directory) as (app, client, paths):
            active = _Transfer(app, paths[0])
            await active.blocked.wait()
            first = len(active.received)
            assert 0 < first < len(_PDF)
            assert (
                await client.delete(paths[0].removesuffix("/preview"))
            ).status_code == 204
            active.resume.set()
            await active.task
            assert len(active.received) == first
            original = gallery_reader.Reader.pin

            def after_read(
                reader: gallery_reader.Reader,
                identifier: uuid.UUID,
                *,
                picture: bool,
            ) -> gallery_reader.Preview:
                pinned = original(reader, identifier, picture=picture)
                future = asyncio.run_coroutine_threadsafe(
                    client.delete(paths[1].removesuffix("/preview")), loop
                )
                assert future.result(timeout=5).status_code == 204
                return pinned

            loop = asyncio.get_running_loop()
            with mock.patch.object(gallery_reader.Reader, "pin", after_read):
                result = await client.get(
                    paths[1].replace("/preview", f"/{route}"),
                    headers={f"X-{route}": "1"},
                )
                assert result.status_code == 404
                assert "etag" not in result.headers

    asyncio.run(scenario())


async def _read_at_capacity(
    client: httpx2.AsyncClient, path: str, preview_path: str
) -> None:
    busy = await client.post(path, json={"format": "word", "answers": {}})
    assert busy.status_code == 503
    assert (
        api_models.ErrorResponse.model_validate_json(busy.content).code.value
        == "server_busy"
    )
    async with asyncio.timeout(2):
        result = await client.get(preview_path, headers=_MARKER)
    assert (result.status_code, result.content) == (200, _PDF)


async def _saturate_saves(
    client: httpx2.AsyncClient, path: str, preview_path: str
) -> None:
    release = asyncio.Event()
    converting = asyncio.Event()
    full = asyncio.Event()
    active = 0
    original = conversation.Conversation.convert

    async def convert(
        converter: conversation.Conversation,
        template: uuid.UUID,
        document: bytes,
    ) -> bytes:
        converting.set()
        await release.wait()
        return await original(converter, template, document)

    async def fill(*_args: object, **_kwargs: object) -> bytes:
        nonlocal active
        active += 1
        if active == 10:
            full.set()
        await release.wait()
        active -= 1
        return b"PK"

    with mock.patch.object(conversation.Conversation, "convert", convert):
        pdf = asyncio.create_task(
            client.post(path, json={"format": "pdf", "answers": {}})
        )
        await converting.wait()
        with mock.patch.object(checking.DocumentPrograms, "fill", fill):
            saves = [
                asyncio.create_task(
                    client.post(path, json={"format": "word", "answers": {}})
                )
                for _ in range(60)
            ]
            try:
                await full.wait()
                await _read_at_capacity(client, path, preview_path)
                assert active == 10
                assert all(not task.done() for task in [pdf, *saves])
            finally:
                release.set()
                results = await asyncio.gather(pdf, *saves)
            assert all(response.status_code == 200 for response in results)


def test_preview_during_saves(data_directory: pathlib.Path) -> None:
    """Preview works with blocked sends, a busy converter and a full queue."""

    async def scenario() -> None:
        async with _server(data_directory) as (app, client, paths):
            path = paths[0].replace("/preview", "/documents")
            held = [
                _Transfer(app, path, body=b'{"format":"word","answers":{}}')
                for _ in range(2)
            ]
            try:
                for transfer in held:
                    await transfer.blocked.wait()
                    assert transfer.status == 200
                    assert transfer.received.startswith(b"PK")
                await _saturate_saves(client, path, paths[1])
            finally:
                for transfer in held:
                    transfer.resume.set()
                await asyncio.gather(*(transfer.task for transfer in held))

    asyncio.run(scenario())
