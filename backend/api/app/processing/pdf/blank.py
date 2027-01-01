"""Exports gallery previews from a copy that shows the upload."""

import asyncio
import uuid

from app import errors
from app import png
from app.library import gallery
from app.processing import checking
from app.processing import work_queue
from app.processing.pdf import converters
from app.word import sizing
from app.word.filling import order

EXPORT_SECONDS = 20.0
# It holds no answers, so none can reach a preview.
_AS_UPLOADED = order.Order(
    values={}, kinds={}, dates=[], for_pdf=True, as_uploaded=True
)


def _pixels(measured: bytes) -> tuple[int, int]:
    """Scales the isolated reader's twips to the nearest whole pixels.

    Returns:
        The width and height for Writer.

    Raises:
        errors.RefusedError: No safe first-page dimensions were returned.
    """
    width, _, height = measured.partition(b" ")
    if not all(
        side.isdigit() and sizing.MIN_TWIPS <= int(side) <= sizing.MAX_TWIPS
        for side in (width, height)
    ):
        raise errors.RefusedError(*converters.FAILED)
    longest = max(int(width), int(height))
    return (
        round(int(width) * png.MAX_SIDE / longest),
        round(int(height) * png.MAX_SIDE / longest),
    )


class Renderer:
    """Shares the application's fill and converter limits."""

    def __init__(
        self,
        programs: checking.DocumentPrograms,
        queue: work_queue.WorkQueue,
        running: converters.Converters,
    ) -> None:
        """Uses the same workers as downloads."""
        self._programs = programs
        self._queue = queue
        self._running = running

    def spare(self, identifier: uuid.UUID, *, picture: bool = False) -> bool:
        """Returns whether both isolated steps have idle capacity."""
        return (
            self._running.spare(identifier, picture=picture)
            and self._queue.spare()
        )

    async def render(
        self,
        identifier: uuid.UUID,
        content: bytes,
        publish: gallery.Publish | None,
    ) -> bytes | None:
        """Makes one copy, publishes any missing PDF, then exports page one.

        Args:
            identifier: Template that owns this turn.
            content: Verified upload.
            publish: Installs the PDF and decides whether to continue.
                None when the PDF is already valid.

        Returns:
            The PNG or None if interrupted.

        Raises:
            errors.RefusedError: A required export failed or ran out of time.
        """
        if not self.spare(identifier, picture=publish is None):
            return None

        async def fill() -> bytes:
            await self._programs.find_fields(
                checking.Source(identifier, content)
            )
            return await self._programs.fill(content, _AS_UPLOADED)

        document = await self._queue.idle(fill)
        if document is None:
            return None
        deadline = asyncio.get_running_loop().time() + EXPORT_SECONDS
        try:
            if publish is not None:
                async with asyncio.timeout_at(deadline):
                    pdf = await self._running.prepare(identifier, document)
                if pdf is None or not await publish(pdf):
                    return None
            async with asyncio.timeout_at(deadline):
                return await self._picture(identifier, document)
        except TimeoutError as error:
            raise errors.RefusedError(*converters.FAILED) from error

    async def _picture(
        self, identifier: uuid.UUID, document: bytes
    ) -> bytes | None:
        """Returns a sized first page if both idle turns are available."""
        if not self.spare(identifier, picture=True):
            return None
        measured = await self._queue.idle(
            lambda: self._programs.page_size(document)
        )
        if measured is None:
            return None
        return await self._running.prepare(
            identifier, document, _pixels(measured)
        )
