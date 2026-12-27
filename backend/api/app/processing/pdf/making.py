"""Makes a PDF of a filled template, for a client that still waits."""

import asyncio
from collections.abc import Coroutine
import uuid

import fastapi
from starlette import requests

from app import errors
from app.processing import document_maker
from app.processing.pdf import converters

# A request is answered within a minute, so filling, waiting and converting
# share this much.
ANSWER_SECONDS = 55.0


async def _departure(request: fastapi.Request) -> None:
    """Returns once the client of a request has left."""
    while (await request.receive())["type"] != "http.disconnect":
        pass


async def _while_waited_for(
    request: fastapi.Request, work: Coroutine[None, None, bytes]
) -> bytes:
    """Does some work, and cancels it if the client leaves first.

    Returns:
        The work's result.

    Raises:
        requests.ClientDisconnect: The client left.
    """
    working = asyncio.create_task(work)
    departure = asyncio.create_task(_departure(request))
    try:
        await asyncio.wait(
            [working, departure], return_when=asyncio.FIRST_COMPLETED
        )
        if not working.done():
            raise requests.ClientDisconnect
        return working.result()
    finally:
        working.cancel()
        departure.cancel()
        await asyncio.wait([working, departure])


async def make(
    template: uuid.UUID,
    answers: dict[str, str | bool],
    request: fastapi.Request,
    maker: document_maker.DocumentMaker,
    running: converters.Converters,
) -> bytes:
    """Fills a template and converts the document. Keeps neither.

    Args:
        template: The template's ID.
        answers: The answers, by field ID.
        request: The request that asks for the PDF, whose body has been read.
        maker: Fills the template.
        running: The converters.

    Returns:
        The PDF.

    Raises:
        errors.RefusedError: As for the Word document, or there is no PDF.
        requests.ClientDisconnect: The client left.
    """
    # Filling would be wasted.
    if not running.available:
        # The refusal speaks of the Word download, which needs the template.
        await maker.require_fillable(template, request)
        raise errors.RefusedError(*converters.UNAVAILABLE)
    try:
        async with asyncio.timeout(ANSWER_SECONDS):
            document = await maker.make(
                template, answers, request, for_pdf=True
            )
            return await _while_waited_for(
                request, running.convert(template, document)
            )
    except TimeoutError as error:
        raise errors.RefusedError(*converters.FAILED) from error
