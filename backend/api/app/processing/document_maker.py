"""Makes a filled document from a stored template."""

import contextlib
import functools
import uuid

import fastapi
from fastapi import concurrency

from app import api_models
from app import config
from app.library import template_library
from app.processing import checking
from app.processing import work_queue
from app.word.filling import prepare

# The refusal of a document that has no place or turn, also for its PDF.
BUSY = (
    api_models.ErrorCode.SERVER_BUSY,
    "Many documents are being made just now. Try again in a minute.",
)


def create_queue(settings: config.Settings) -> work_queue.WorkQueue:
    """Creates the queue of documents to fill.

    Returns:
        The queue, with every place and turn free.
    """
    return work_queue.WorkQueue(
        at_once=settings.active_fills,
        places=settings.active_fills + settings.waiting_fills,
        wait_seconds=settings.fill_wait_seconds,
        busy=BUSY,
    )


class DocumentMaker:
    """Fills templates, and keeps neither answers nor documents."""

    def __init__(
        self,
        library: template_library.TemplateLibrary,
        programs: checking.DocumentPrograms,
        queue: work_queue.WorkQueue,
        place: contextlib.ExitStack,
    ) -> None:
        """Sets what documents are made with.

        Args:
            library: Holds the templates.
            programs: Check and fill documents.
            queue: Limits how much is done at once.
            place: Held since before the answers arrived, until filling ends.
        """
        self._library = library
        self._programs = programs
        self._queue = queue
        self._place = place

    async def require_fillable(
        self, identifier: uuid.UUID, request: fastapi.Request
    ) -> None:
        """Refuses a template that no document can be made from.

        Args:
            identifier: The template's ID.
            request: The request that asks about it.

        Raises:
            errors.RefusedError: There is no such template, it is in the
                recycle bin, or its file cannot be read now.
        """
        with self._place:
            async with self._queue.turn(request):
                await concurrency.run_in_threadpool(
                    self._library.content, identifier
                )

    async def make(
        self,
        identifier: uuid.UUID,
        answers: dict[str, str | bool],
        request: fastapi.Request,
        *,
        for_pdf: bool = False,
    ) -> bytes:
        """Fills an inspected template in isolation.

        One turn includes any needed discovery, checking the answers, writing
        the dates and replacing the fields.

        Args:
            identifier: The template's ID.
            answers: The answers, by field ID.
            request: The request that asks for the document.
            for_pdf: Whether LibreOffice is to make a PDF of it.

        Returns:
            The document.

        Raises:
            errors.RefusedError: There is no such template, an answer is not
                accepted, or the document cannot be filled now.
        """
        with self._place:
            async with self._queue.turn(request):
                content = await concurrency.run_in_threadpool(
                    self._library.content, identifier
                )
                scan = await self._programs.find_fields(
                    checking.Source(identifier, content)
                )
                written = await concurrency.run_in_threadpool(
                    functools.partial(
                        prepare.make, scan, answers, for_pdf=for_pdf
                    )
                )
                return await self._programs.fill(content, written)
