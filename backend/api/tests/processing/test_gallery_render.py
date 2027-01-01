"""Tests the gallery worker at application startup and shutdown."""

import asyncio
import pathlib
import time
from unittest import mock
import uuid

import apps
import converter_stand_in
import documents
from fastapi import testclient
import filled
import png_frames
import stores

from app import api_models
from app.library import gallery
from app.processing.pdf import previews

_LETTER = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'


async def _pending(
    client: testclient.TestClient, path: str, marker: str
) -> None:
    response = await asyncio.to_thread(client.get, path, headers={marker: "1"})
    assert response.status_code == 409
    assert (
        api_models.ErrorResponse.model_validate_json(
            response.content
        ).code.value
        == "preview_pending"
    )


def _wait_for_file(target: pathlib.Path) -> None:
    deadline = time.monotonic() + 5
    while not target.exists():
        assert time.monotonic() < deadline, "Picture was not installed."
        time.sleep(0.01)


async def _picture(
    client: testclient.TestClient,
    stand: converter_stand_in.StandIn,
    data_directory: pathlib.Path,
    identifier: uuid.UUID,
) -> None:
    path = f"/api/templates/{identifier}/thumbnail"
    await _pending(client, path, "X-Thumbnail")
    image = png_frames.IMAGE
    await stand.send(b"picture %d\n" % len(image) + image + b"ready\n")
    target = data_directory / "gallery" / f"{identifier}.png"
    await asyncio.to_thread(_wait_for_file, target)
    marker = {"X-Thumbnail": "1"}
    picture = await asyncio.to_thread(client.get, path, headers=marker)
    assert (picture.status_code, picture.content) == (200, image)
    check = await asyncio.to_thread(
        client.get,
        path,
        headers={**marker, "X-Preview-Check": picture.headers["etag"]},
    )
    assert (check.status_code, check.content) == (204, b"")


def test_upload_prepares_previews(data_directory: pathlib.Path) -> None:
    """An upload starts a conversion on the application's socket."""

    async def scenario(
        client: testclient.TestClient, stand: converter_stand_in.StandIn
    ) -> None:
        await stand.connect()
        try:
            await asyncio.to_thread(
                converter_stand_in.wait_for_converter, client
            )
            source = documents.docx(
                documents.paragraph("Visible {{name}}") + _LETTER
            )
            response = await asyncio.to_thread(stores.upload, client, source)
            assert response.status_code == 201
            identifier = api_models.Template.model_validate_json(
                response.content
            ).id
            base = f"/api/templates/{identifier}"
            document = await stand.read_document()
            shown = filled.paragraphs(filled.part(document))
            assert shown == ["Visible \u202fname\u202f\u200e"]
            await _pending(client, base + "/preview", "X-Preview")
            await stand.answer()
            assert await stand.read_document(size=(396, 512)) == document
            ready = await asyncio.to_thread(
                client.get, base + "/preview", headers={"X-Preview": "1"}
            )
            assert ready.status_code == 200
            assert ready.content == converter_stand_in.PDF
            pdf = data_directory / "gallery" / f"{identifier}.pdf"
            assert converter_stand_in.PDF in pdf.read_bytes()
            await _picture(client, stand, data_directory, identifier)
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
    renderer = previews.Renderer(mock.Mock(), mock.Mock(), running)
    worker = gallery.Gallery(store, data_directory)
    with mock.patch.object(store, "content", wraps=store.content) as read:
        assert (
            asyncio.run(worker.run_once(renderer.render, renderer.spare)) == 0
        )
    running.spare.assert_called_once_with(template.id, picture=False)
    read.assert_not_called()
