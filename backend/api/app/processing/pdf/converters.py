"""Shares connected converters between downloads and gallery exports."""

import asyncio
from collections.abc import Sequence
import logging
import pathlib
import socket
import types
from typing import Self
import uuid

from app import api_models
from app import errors
from app.processing import document_maker
from app.processing.pdf import conversation
from app.processing.pdf import dispatcher
from app.processing.pdf import sockets
from app.processing.pdf import wire

WAIT_SECONDS = 10.0
FAILED = (
    api_models.ErrorCode.CONVERSION_FAILED,
    (
        "This document can't be made into a PDF here. Download the Word file "
        "and save it as a PDF in Word."
    ),
)
UNAVAILABLE = (
    api_models.ErrorCode.CONVERTER_UNAVAILABLE,
    "PDFs can't be made just now. The Word download still works.",
)
_LOGGER = logging.getLogger("uvicorn.error")


class Converters:
    """The converters that connect to the app, one in each folder."""

    def __init__(self, folders: Sequence[pathlib.Path]) -> None:
        """Sets the folders that are shared with converters."""
        self._folders = tuple(folders)
        self._pdf_only: set[str] = set()
        self._turns = dispatcher.Dispatcher[conversation.Conversation]()
        self._listeners: list[socket.socket] = []
        self._tasks: list[asyncio.Task[None]] = []

    @property
    def available(self) -> bool:
        """Whether any converter is connected."""
        return self._turns.available

    async def _hold(self, connection: socket.socket) -> None:
        folder = str(connection.getsockname())
        peer = conversation.Conversation(connection, self._turns)
        peer.pictures = folder not in self._pdf_only
        try:
            await peer.hold()
        except wire.WrongReplyError:
            peer.pictures = False
            raise
        finally:
            if not peer.pictures:
                self._pdf_only.add(folder)

    async def __aenter__(self) -> Self:
        """Starts to listen, without waiting for any converter.

        A folder whose socket cannot be made is left out, with one line in the
        log.

        Returns:
            Itself.
        """
        for folder in self._folders:
            try:
                listener = sockets.listen(folder)
            except OSError as error:
                _LOGGER.warning(
                    "No converter can connect in %s: %s", folder, error.strerror
                )
                continue
            self._listeners.append(listener)
            self._tasks.append(
                asyncio.create_task(sockets.serve(listener, self._hold))
            )
        return self

    async def __aexit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: types.TracebackType | None,
    ) -> None:
        """Hangs up on every converter and stops listening."""
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.wait(self._tasks)
        for listener in self._listeners:
            listener.close()

    async def _take(
        self,
        template: uuid.UUID,
        deadline: float,
        size: int,
        *,
        again: bool,
    ) -> conversation.Conversation:
        """Waits for a converter.

        Returns:
            The one to use.

        Raises:
            errors.RefusedError: None became free, or none is connected.
        """
        try:
            return await self._turns.take(
                template, deadline, size=size, again=again
            )
        except dispatcher.FullError as error:
            raise errors.RefusedError(*document_maker.BUSY) from error
        except TimeoutError as error:
            refusal = document_maker.BUSY if self.available else UNAVAILABLE
            raise errors.RefusedError(*refusal) from error

    async def convert(self, template: uuid.UUID, document: bytes) -> bytes:
        """Makes a PDF of a filled document.

        Cancelling it stops the conversion.

        Args:
            template: The document's template, which can use only some of the
                converters at once.
            document: The filled document.

        Returns:
            The PDF.

        Raises:
            errors.RefusedError: There is no converter or no free one, or the
                document cannot be converted.
        """
        if not self.available:
            raise errors.RefusedError(*UNAVAILABLE)
        if len(document) > wire.MAX_DOCUMENT_BYTES:
            raise errors.RefusedError(*FAILED)
        deadline = asyncio.get_running_loop().time() + WAIT_SECONDS
        again = False
        while True:
            converter = await self._take(
                template, deadline, len(document), again=again
            )
            try:
                return await converter.convert(template, document)
            except conversation.NotSentError:
                again = True
            except conversation.FailedError as error:
                raise errors.RefusedError(*FAILED) from error

    def spare(self, template: uuid.UUID, *, picture: bool = False) -> bool:
        """Returns whether a preview copy could use a converter now."""
        return self._turns.spare(
            template, lambda peer: not picture or peer.pictures
        )

    async def prepare(
        self,
        template: uuid.UUID,
        document: bytes,
        size: tuple[int, int] | None = None,
    ) -> bytes | None:
        """Borrows a converter through cleanup for one gallery export.

        Returns:
            The output, or None if interrupted or no converter was free.

        Raises:
            errors.RefusedError: The conversion failed.
        """
        if len(document) > wire.MAX_DOCUMENT_BYTES:
            raise errors.RefusedError(*FAILED)
        loan = None
        try:
            async with asyncio.timeout(None) as stop:
                loan = self._turns.borrow(
                    template, stop, lambda peer: size is None or peer.pictures
                )
                if loan is None:
                    return None
                return await loan.converter.convert(template, document, size)
        except TimeoutError, conversation.NotSentError:
            return None
        except conversation.FailedError as error:
            if not self.available or (
                loan and not loan.converter.pictures and size is not None
            ):
                return None
            raise errors.RefusedError(*FAILED) from error
        finally:
            if loan:
                loan.stop = None
                await loan.returned.wait()
