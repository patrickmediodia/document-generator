"""Tests the gallery worker at application startup and shutdown."""

import asyncio
import pathlib
from unittest import mock

import apps
import converter_stand_in
from fastapi import testclient
import filled
import stores

from app import api_models
from app.library import gallery
from app.processing.pdf import blank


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
            identifier = api_models.Template.model_validate_json(
                response.content
            ).id
            document = await stand.read_document()
            assert filled.paragraphs(filled.part(document)) == [""]
            path = f"/api/templates/{identifier}/preview"
            pending = await asyncio.to_thread(
                client.get, path, headers={"X-Preview": "1"}
            )
            assert pending.status_code == 409
            assert (
                api_models.ErrorResponse.model_validate_json(
                    pending.content
                ).code.value
                == "preview_pending"
            )
            await stand.answer()
            target = data_directory / "gallery" / f"{identifier}.pdf"
            for _ in range(500):
                if target.exists():
                    break
                await asyncio.sleep(0.01)
            assert converter_stand_in.PDF in target.read_bytes()
            ready = await asyncio.to_thread(
                client.get, path, headers={"X-Preview": "1"}
            )
            assert ready.status_code == 200
            assert ready.content == converter_stand_in.PDF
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


def test_busy_converter(data_directory: pathlib.Path) -> None:
    """An occupied converter prevents even the initial source read."""
    store = stores.store(data_directory)
    store.prepare()
    template = store.add(stores.template(stores.LETTER), stores.LETTER)
    running = mock.Mock()
    running.spare.return_value = False
    renderer = blank.Renderer(mock.Mock(), mock.Mock(), running)
    worker = gallery.Gallery(store, data_directory)
    with mock.patch.object(store, "content", wraps=store.content) as read:
        assert (
            asyncio.run(worker.run_once(renderer.render, renderer.spare)) == 0
        )
    running.spare.assert_called_once_with(template.id, picture=False)
    read.assert_not_called()
