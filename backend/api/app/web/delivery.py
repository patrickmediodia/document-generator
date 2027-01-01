"""Answers generation with local bytes or the status of a pending claim."""

import asyncio
from collections.abc import AsyncIterator
import dataclasses
import ntpath
import unicodedata
import urllib.parse
import uuid

import fastapi
from fastapi import concurrency
from starlette import types

from app import api_models
from app.authentication import downloads
from app.authentication import installation
from app.processing import departure
from app.web import dependencies
from app.word import media_types


def _disposition(name: str, media_type: str) -> str:
    """Names the saved file after the template.

    Replaces only what browsers replace in a name that the page chooses, so
    that a file is named as with sign-in off. Windows device names also get a
    prefix.

    Returns:
        The value of the Content-Disposition header.
    """
    extension = "docx" if media_type == media_types.FILES[0] else "pdf"
    safe = "".join(
        "_"
        if c in '<>:"/\\|?*' or unicodedata.category(c).startswith("C")
        else c
        for c in name
    )
    stem = safe.encode()[:180].decode(errors="ignore").strip() or "Document"
    if ntpath.isreserved(f"{stem}.{extension}"):
        stem = "_" + stem
    encoded = urllib.parse.quote(stem, safe="")
    return f"attachment; filename*=UTF-8''{encoded}.{extension}"


class _Status(fastapi.Response):
    """Keeps the POST alive only while the browser can still claim its file."""

    def __init__(
        self, outputs: downloads.Outputs, output: downloads.Output
    ) -> None:
        super().__init__(
            media_type="text/plain", headers={"x-accel-buffering": "no"}
        )
        del self.headers["content-length"]
        self._outputs = outputs
        self._output = output

    async def _disconnect(self, request: fastapi.Request) -> None:
        await departure.wait(request)
        self._outputs.withdraw(self._output)

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        output = self._output
        leaving = asyncio.create_task(
            self._disconnect(fastapi.Request(scope, receive))
        )
        ended = asyncio.create_task(output.owner.ended.wait())
        claimed = asyncio.create_task(output.claimed.wait())
        try:
            self._outputs.publish(output)
            async with asyncio.timeout_at(output.deadline):
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": self.raw_headers,
                    }
                )
                await send(
                    {
                        "type": "http.response.body",
                        "body": f"ready {output.identifier}\n".encode(),
                        "more_body": True,
                    }
                )
            await asyncio.wait(
                [leaving, ended, claimed],
                timeout=max(
                    0, output.deadline - asyncio.get_running_loop().time()
                ),
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            self._outputs.withdraw(output)
            for task in (leaving, ended, claimed):
                task.cancel()
        if leaving.done():
            leaving.result()
        else:
            line = b"released\n" if output.claimed.is_set() else b"expired\n"
            async with asyncio.timeout(downloads.SEND_SECONDS):
                await send({"type": "http.response.body", "body": line})


@dataclasses.dataclass
class Delivery:
    """Binds a result to the operation that generated it."""

    template_id: uuid.UUID
    name: str = ""
    pending: tuple[downloads.Outputs, downloads.Output] | None = None

    def respond(self, data: bytes, media_type: str) -> fastapi.Response:
        """Returns the file locally, or only status text when signed in."""
        if not self.pending:
            return fastapi.Response(data, media_type=media_type)
        outputs, output = self.pending
        output.file = downloads.File(
            data, media_type, _disposition(self.name, media_type)
        )
        return _Status(outputs, output)


async def reserve(
    template_id: uuid.UUID,
    # FastAPI calls this only for a body that matches the schema, so that no
    # other body takes a place.
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    library: dependencies.LibraryDep,
) -> AsyncIterator[Delivery]:
    """Reserves a signed-in operation before filling.

    Yields:
        A delivery for the requested template.
    """
    del document
    if site := installation.active(request):
        with site.outputs.reserve(request.state.session) as output:
            template = await concurrency.run_in_threadpool(
                library.get, template_id
            )
            yield Delivery(template_id, template.name, (site.outputs, output))
    else:
        yield Delivery(template_id)
