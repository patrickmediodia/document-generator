"""Tests durable pictures and their independence from gallery PDFs."""

import asyncio
import datetime
import os
import pathlib
from unittest import mock
import uuid

import bins
import prepared
import pytest
import stores

from app import api_models
from app import errors
from app.library import gallery
from app.library import gallery_generation
from app.library import gallery_reader

_PDF = b"%PDF-1.7\nblank\n%%EOF\n"


def test_recover_picture(data_directory: pathlib.Path) -> None:
    """Publish PDF first, then reuse it after losing the picture."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    worker = gallery.Gallery(store, data_directory)
    phases = []

    async def render(
        identifier: uuid.UUID,
        content: bytes,
        publish: gallery.Publish | None,
    ) -> bytes:
        assert identifier == key and content == stores.LETTER
        phases.append(publish is not None)
        if publish:
            assert await publish(_PDF)
        assert worker.read(key) == _PDF
        return prepared.PNG

    assert asyncio.run(worker.run_once(render)) == 1
    assert worker.reader.pin(key, picture=True).content == prepared.PNG
    folder = data_directory / "gallery"
    record = folder / f"{key}.png"
    assert record.stat().st_mode & 0o777 == 0o600
    record.unlink()
    assert asyncio.run(worker.run_once(render)) == 0
    assert asyncio.run(worker.run_once(render)) == 0
    assert phases == [True, False]
    assert worker.reader.pin(key, picture=True).content == prepared.PNG


def test_picture_retry(data_directory: pathlib.Path) -> None:
    """Outages cost no retries. Failures back off independently of PDFs."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    clock = bins.Clock()
    attempts = []

    async def render(
        identifier: uuid.UUID, content: bytes, publish: gallery.Publish | None
    ) -> bytes | None:
        assert identifier == key and content == stores.LETTER
        attempts.append(publish is not None)
        if publish:
            assert await publish(_PDF)
        if len(attempts) <= 2:
            return None
        if len(attempts) == 3:
            raise errors.RefusedError(
                api_models.ErrorCode.PREVIEW_UNAVAILABLE, "Failed"
            )
        return b"invalid"

    for seconds, count in [
        (0, 1),
        (0, 2),
        (0, 3),
        (29, 3),
        (1, 4),
        (299, 4),
        (1, 5),
        (600, 5),
    ]:
        clock.time += datetime.timedelta(seconds=seconds)
        worker = gallery.Gallery(
            stores.store(data_directory), data_directory, clock
        )
        asyncio.run(worker.run_once(render))
        assert len(attempts) == count
        assert worker.read(key) == _PDF
        with pytest.raises(gallery_reader.Unavailable):
            worker.reader.pin(key, picture=True)
        if count < 5:
            assert worker.requeue(key, picture=True) == "No exhausted retries"
    assert attempts == [True, False, False, False, False]
    assert worker.requeue(key) == "No exhausted retries"
    assert worker.requeue(key, picture=True) == "Reset exhausted retries"
    assert asyncio.run(worker.run_once(prepared.fixed(None))) == 0
    assert worker.reader.pin(key, picture=True).content == prepared.PNG


@pytest.mark.parametrize("action", ["delete", "restore", "generation"])
def test_late_picture(data_directory: pathlib.Path, action: str) -> None:
    """A late PNG cannot undo deletion, a lease retirement or a restore."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    worker = gallery.Gallery(store, data_directory)

    async def render(
        identifier: uuid.UUID, content: bytes, publish: gallery.Publish | None
    ) -> bytes:
        assert identifier == key and content == stores.LETTER
        assert publish and await publish(_PDF)
        assert worker.read(key) == _PDF
        with pytest.raises(errors.RefusedError) as pending:
            worker.reader.pin(key, picture=True)
        assert pending.value.code == api_models.ErrorCode.PREVIEW_PENDING
        if action == "generation":
            (data_directory / "gallery.key").write_bytes(os.urandom(32))
        else:
            recycle = bins.of(store)
            recycle.move(key)
            if action == "delete":
                recycle.delete_for_good(key)
            else:
                recycle.restore(key)
        return prepared.PNG

    assert asyncio.run(worker.run_once(render)) == 1
    folder = data_directory / "gallery"
    assert not (folder / f"{key}.png").exists()
    assert not (folder / "stage").exists()
    if action == "restore":
        assert worker.read(key) == _PDF
    else:
        assert asyncio.run(worker.run_once(None)) == 0
        assert list(folder.iterdir()) == [folder / "owner"]


def test_repair_picture(data_directory: pathlib.Path) -> None:
    """Reject copied and linked pictures, then repair under the shared quota."""
    store = stores.store(data_directory)
    store.prepare()
    first = store.add(stores.template(stores.LETTER), stores.LETTER).id
    second = store.add(stores.template(b"other"), b"other").id
    worker = gallery.Gallery(store, data_directory)
    assert asyncio.run(worker.run_once(prepared.fixed(_PDF))) == 2
    folder = data_directory / "gallery"
    source = folder / f"{first}.png"
    target = folder / f"{second}.png"
    target.write_bytes(source.read_bytes())
    with pytest.raises(gallery_reader.Unavailable):
        worker.reader.pin(second, picture=True)
    target.unlink()
    target.symlink_to(source)
    with pytest.raises(gallery_reader.Unavailable):
        worker.reader.pin(second, picture=True)
    render = mock.AsyncMock(return_value=prepared.PNG)
    space = folder / "reserved"
    with space.open("wb") as file:
        file.truncate(2 * 1024**3)
    assert asyncio.run(worker.run_once(render)) == 0
    render.assert_not_awaited()
    with space.open("wb") as file:
        file.truncate(2 * 1024**3 - 1024**2)
    assert asyncio.run(worker.run_once(render)) == 0
    render.assert_awaited_once_with(second, b"other", None)
    assert not target.is_symlink()
    assert worker.reader.pin(second, picture=True).content == prepared.PNG
    assert worker.reader.pin(first, picture=True).content == prepared.PNG


def test_export_deadline(data_directory: pathlib.Path) -> None:
    """A deadline during the atomic PDF write cannot replace it with failure."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    worker = gallery.Gallery(store, data_directory)

    async def render(
        identifier: uuid.UUID, content: bytes, publish: gallery.Publish | None
    ) -> bytes:
        assert identifier == key and content == stores.LETTER and publish
        try:
            async with asyncio.timeout(0):
                await publish(_PDF)
        except TimeoutError as error:
            raise errors.RefusedError(
                api_models.ErrorCode.PREVIEW_UNAVAILABLE, "Deadline"
            ) from error
        pytest.fail("Missing timeout")

    asyncio.run(worker.run_once(render))
    assert worker.read(key) == _PDF


def test_picture_outage(data_directory: pathlib.Path) -> None:
    """An incompatible converter cannot claim picture work or retry a PDF."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    worker = gallery.Gallery(store, data_directory)
    assert asyncio.run(worker.run_once(prepared.fixed(_PDF))) == 1
    record = data_directory / "gallery" / f"{key}.png"
    record.unlink()

    def spare(identifier: uuid.UUID, *, picture: bool = False) -> bool:
        assert identifier == key
        return not picture

    render = mock.AsyncMock()
    with mock.patch.object(os, "unlink", wraps=os.unlink) as remove:
        assert asyncio.run(worker.run_once(render, spare)) == 0
        remove.assert_not_called()
    render.assert_not_awaited()
    assert worker.read(key) == _PDF
    render.return_value = b"invalid"
    assert asyncio.run(worker.run_once(render)) == 0
    render.assert_awaited_once_with(key, stores.LETTER, None)
    assert record.exists()
    assert bins.remove(store, key)
    assert asyncio.run(worker.run_once(None)) == 0
    assert not record.exists()


@pytest.mark.parametrize(
    "recipe", ["blank-pdf-1", "uploaded-pdf-1", "uploaded-pdf-2"]
)
@pytest.mark.parametrize("exhausted", ["neither", "pdf", "png"])
def test_previous_recipe(
    data_directory: pathlib.Path, exhausted: str, recipe: str
) -> None:
    """Old previews and exhausted retries both trigger a full rebuild."""
    store = stores.store(data_directory)
    store.prepare()
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    clock = bins.Clock()
    worker = gallery.Gallery(store, data_directory, clock)

    async def old(
        identifier: uuid.UUID, content: bytes, publish: gallery.Publish | None
    ) -> bytes:
        assert identifier == key and content == stores.LETTER
        if exhausted == "pdf":
            raise errors.RefusedError(
                api_models.ErrorCode.PREVIEW_UNAVAILABLE, "Failed"
            )
        if publish:
            assert await publish(_PDF)
        return b"invalid" if exhausted == "png" else prepared.PNG

    with mock.patch.object(gallery_generation, "_RECIPE", recipe):
        attempts = mock.AsyncMock(side_effect=old)
        for _ in range(4):
            asyncio.run(worker.run_once(attempts))
            clock.time += datetime.timedelta(seconds=600)
        assert worker.read(key) == (None if exhausted == "pdf" else _PDF)
        assert attempts.await_count == (1 if exhausted == "neither" else 3)
        if exhausted == "neither":
            assert worker.reader.pin(key, picture=True).content == prepared.PNG

    current = gallery.Gallery(stores.store(data_directory), data_directory)
    assert current.read(key) is None
    with pytest.raises(gallery_reader.Unavailable):
        current.reader.pin(key, picture=True)
    assert asyncio.run(current.run_once(prepared.fixed(_PDF))) == 1
    restart = gallery.Gallery(stores.store(data_directory), data_directory)
    assert restart.read(key) == _PDF
    assert restart.reader.pin(key, picture=True).content == prepared.PNG
