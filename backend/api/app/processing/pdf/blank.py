"""Fills only blank copies for gallery preparation."""

import asyncio
import uuid

from app.processing import checking
from app.processing import work_queue
from app.processing.pdf import converters
from app.word.filling import prepare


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

    def spare(self, identifier: uuid.UUID) -> bool:
        """Returns whether both isolated steps have idle capacity."""
        return self._running.spare(identifier) and self._queue.spare()

    async def render(
        self, identifier: uuid.UUID, content: bytes
    ) -> bytes | None:
        """Returns a blank PDF or pauses when capacity is unavailable."""
        if not self.spare(identifier):
            return None

        async def fill() -> bytes:
            scan = await self._programs.find_fields(
                checking.Source(identifier, content)
            )
            written = await asyncio.to_thread(
                prepare.make, scan, {}, for_pdf=True
            )
            return await self._programs.fill(content, written)

        document = await self._queue.idle(fill)
        if document is None:
            return None
        return await self._running.prepare(identifier, document)
