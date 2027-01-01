"""Supplies synthetic gallery exports for library and delivery tests."""

import asyncio
import base64
from collections.abc import Awaitable, Callable
import pathlib
from unittest import mock
import uuid

import stores

from app.library import gallery

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAACXBIWXMAAA7EAAAO"
    "xAGVKw4bAAAADklEQVR4nGP4DwYMEAoAU7oL9ZisIGcAAAAASUVORK5CYII="
)


def render(
    export: Callable[[uuid.UUID, bytes], Awaitable[bytes | None]],
) -> gallery.Render:
    """Returns a renderer that adds a picture to a test's PDF export."""

    async def both(
        identifier: uuid.UUID, content: bytes, publish: gallery.Publish | None
    ) -> bytes | None:
        if publish is not None:
            pdf = await export(identifier, content)
            if pdf is None or not await publish(pdf):
                return None
        return PNG

    return both


def fixed(pdf: bytes | None) -> gallery.Render:
    """Returns a renderer with a fixed PDF result."""
    return render(mock.AsyncMock(return_value=pdf))


def ready(directory: pathlib.Path, pdf: bytes) -> uuid.UUID:
    """Returns the ID of a template with both files ready before startup."""
    store = stores.store(directory)
    store.prepare()
    saved = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, directory)
    assert asyncio.run(worker.run_once(fixed(pdf))) == 1
    return saved.id
