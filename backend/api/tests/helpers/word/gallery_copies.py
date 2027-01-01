"""Makes the gallery's copy of an upload, with the converter mocked."""

import asyncio
from unittest import mock
import uuid

from app import errors
from app.processing import checking
from app.processing import document_maker
from app.processing import work_queue
from app.processing.pdf import blank
from app.processing.pdf import converters

# Ends a body: a field, without which no upload is accepted, and a page size.
END = (
    "<w:p><w:r><w:t>{{field}}</w:t></w:r></w:p>"
    '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
)


def renderer(running: converters.Converters) -> blank.Renderer:
    """Returns the gallery's renderer on real document programs."""
    queue = work_queue.WorkQueue(
        at_once=1, places=1, wait_seconds=1, busy=document_maker.BUSY
    )
    return blank.Renderer(checking.DocumentPrograms(), queue, running)


def make(source: bytes) -> tuple[bytes, bool]:
    """Runs the gallery's renderer on one upload.

    Returns:
        The copy sent to Writer for the PDF, and whether the same copy was
        also sent for a thumbnail.
    """
    running = mock.Mock(spec=converters.Converters)
    running.prepare.side_effect = [b"pdf", b"png"]
    publish = mock.AsyncMock(return_value=True)
    try:
        asyncio.run(
            renderer(running).render(uuid.UUID(int=1), source, publish)
        )
        pictured = True
    except errors.RefusedError:
        pictured = False
    publish.assert_awaited_once_with(b"pdf")
    copies = [sent.args[1] for sent in running.prepare.await_args_list]
    assert len(copies) == 1 + pictured and len(set(copies)) == 1
    return copies[0], pictured
