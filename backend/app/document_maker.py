"""Makes a filled document from a stored template."""

import uuid

import fastapi
from fastapi import concurrency

from app import checking
from app import template_library
from app import upload_queue
from app.word.filling import prepare


class DocumentMaker:
    """Fills templates, and keeps neither answers nor documents."""

    def __init__(
        self,
        library: template_library.TemplateLibrary,
        checker: checking.Checker,
        queue: upload_queue.UploadQueue,
    ) -> None:
        """Sets what documents are made with.

        Args:
            library: Holds the templates.
            checker: Runs the isolated processes.
            queue: Limits how much is done at once.
        """
        self._library = library
        self._checker = checker
        self._queue = queue

    async def make(
        self,
        identifier: uuid.UUID,
        answers: dict[str, str | bool],
        request: fastapi.Request,
    ) -> bytes:
        """Fills a template in two isolated runs.

        The first finds the fields, so that the answers can be checked and the
        dates written here. The second fills them. Both have one turn.

        Args:
            identifier: The template's ID.
            answers: The answers, by field ID.
            request: The request that asks for the document.

        Returns:
            The document.

        Raises:
            errors.RefusedError: There is no such template, an answer is not
                accepted, or the document cannot be filled now.
        """
        async with self._queue.hold(request):
            content = await concurrency.run_in_threadpool(
                self._library.content, identifier
            )
            scan = await self._checker.find_fields(content)
            written = await concurrency.run_in_threadpool(
                prepare.make, scan, answers
            )
            return await self._checker.fill(content, written)
