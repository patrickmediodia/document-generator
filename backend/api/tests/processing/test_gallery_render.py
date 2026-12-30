"""Tests the gallery worker at application startup and shutdown."""

import asyncio
import pathlib
import uuid

import apps
import converter_stand_in
import fastapi
from fastapi import testclient
import filled
import stores

from app.processing import document_maker
from app.processing import work_queue


def test_upload_prepares_pdf(data_directory: pathlib.Path) -> None:
    """An upload starts a blank conversion on the application's socket."""

    async def scenario(
        client: testclient.TestClient, stand: converter_stand_in.StandIn
    ) -> None:
        await stand.connect()
        try:
            await asyncio.to_thread(
                converter_stand_in.wait_for_converter, client
            )
            response = await asyncio.to_thread(stores.upload, client)
            assert response.status_code == 201
            payload: object = response.json()
            assert isinstance(payload, dict)
            identifier = uuid.UUID(str(payload["id"]))
            document = await stand.read_document()
            assert filled.paragraphs(filled.part(document)) == [""]
            await stand.answer()
            target = data_directory / "gallery" / f"{identifier}.pdf"
            for _ in range(500):
                if target.exists():
                    break
                await asyncio.sleep(0.01)
            assert converter_stand_in.PDF in target.read_bytes()
        finally:
            stand.close()

    with converter_stand_in.Folders(1) as folders:
        application = apps.create(
            data_directory, converter_folders=folders.paths
        )
        with testclient.TestClient(
            application, base_url="http://localhost"
        ) as client:
            asyncio.run(
                scenario(client, converter_stand_in.StandIn(folders.paths[0]))
            )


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
