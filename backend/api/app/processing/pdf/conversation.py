"""Holds one converter's connection, and gives it one document at a time."""

import asyncio
import dataclasses
import socket
import uuid

from app.processing.pdf import dispatcher
from app.processing.pdf import wire

# For "ready" after connecting and after each answer.
READY_SECONDS = 5.0
SEND_SECONDS = 5.0
# From the document sent to the last byte of the answer.
ANSWER_SECONDS = 25.0


class NotSentError(Exception):
    """The document did not all reach the converter, so another may take it."""


class FailedError(Exception):
    """The converter has the document, and there is no result of it."""


@dataclasses.dataclass(frozen=True)
class _Job:
    template: uuid.UUID
    document: bytes
    size: tuple[int, int] | None
    # Cancelled when whoever asked has left.
    outcome: asyncio.Future[bytes]


def _fail(outcome: asyncio.Future[bytes], error: Exception) -> None:
    if not outcome.done():
        outcome.set_exception(error)


class Conversation:
    """The app's side of one connection, read whenever it waits for the other.

    A converter is free only while this waits for its next document, so only
    after it has said "ready".
    """

    def __init__(
        self,
        connection: socket.socket,
        turns: dispatcher.Dispatcher[Conversation],
    ) -> None:
        """Sets what is talked over, and where free converters are offered."""
        self._connection = connection
        self._turns = turns
        self._ended = False
        self.pictures = True
        self._job: asyncio.Future[_Job] | None = None

    async def hold(self) -> None:
        """Converts documents until the connection ends.

        Raises:
            wire.BrokenError: The converter said something that is not
                allowed, or hung up.
            TimeoutError: It took too long.
            OSError: The connection failed.
        """
        await self._ready()
        self._turns.join(self)
        try:
            while True:
                await self._serve_one()
        finally:
            self._ended = True
            self._turns.leave(self)

    async def convert(
        self,
        template: uuid.UUID,
        document: bytes,
        size: tuple[int, int] | None = None,
    ) -> bytes:
        """Runs an export after the dispatcher has given out this converter.

        Cancelling it stops the conversion. The converter stays taken until it
        is ready again, and then gives the template's count back itself.

        Args:
            template: The template that the converter was taken for.
            document: The filled document.
            size: The exact output dimensions for a picture.

        Returns:
            The requested PDF or PNG.

        Raises:
            NotSentError: The document did not all reach the converter.
            FailedError: There is no result.
        """
        if self._ended or self._job is None or self._job.done():
            self._turns.finished(template)
            raise NotSentError
        outcome: asyncio.Future[bytes] = (
            asyncio.get_running_loop().create_future()
        )
        self._job.set_result(_Job(template, document, size, outcome))
        return await outcome

    async def _next_job(self, job: asyncio.Future[_Job]) -> _Job:
        """Waits for a document, while nothing may come from the converter.

        Returns:
            What to convert.

        Raises:
            wire.BrokenError: The converter hung up or spoke out of turn.
        """
        loop = asyncio.get_running_loop()
        speaks = asyncio.create_task(loop.sock_recv(self._connection, 1))
        first: list[asyncio.Future[_Job] | asyncio.Future[bytes]]
        first = [job, speaks]
        try:
            await asyncio.wait(first, return_when=asyncio.FIRST_COMPLETED)
            spoke = speaks.done()
        finally:
            speaks.cancel()
            await asyncio.wait([speaks])
        if not spoke:
            return job.result()
        # An error of the connection is as good a reason as what was said.
        speaks.exception()
        raise wire.BrokenError

    def _end_job(self, handed_over: asyncio.Future[_Job]) -> None:
        """Ends a job that was taken on, however far it got."""
        if handed_over.done():
            job = handed_over.result()
            # Settled already, unless it was never sent.
            _fail(job.outcome, NotSentError())
            self._turns.finished(job.template)

    async def _serve_one(self) -> None:
        self._job = asyncio.get_running_loop().create_future()
        self._turns.offer(self)
        try:
            await self._carry_out(await self._next_job(self._job))
        finally:
            self._end_job(self._job)

    async def _send(self, job: _Job) -> None:
        try:
            async with asyncio.timeout(SEND_SECONDS):
                await wire.send_document(
                    self._connection, job.document, job.size
                )
        except OSError:
            # A timeout is one of these errors.
            _fail(job.outcome, NotSentError())
            raise

    async def _answer(self, job: _Job) -> bytes | None:
        """Reads the answer, and says "stop" if nobody waits for it any more.

        Returns:
            The result, or nothing.
        """
        answer = asyncio.create_task(
            wire.read_answer(self._connection, job.size)
        )
        first: list[asyncio.Future[bytes | None] | asyncio.Future[bytes]]
        first = [answer, job.outcome]
        try:
            await asyncio.wait(first, return_when=asyncio.FIRST_COMPLETED)
            if job.outcome.cancelled():
                await wire.send_stop(self._connection)
            return await answer
        finally:
            # The reader must be gone before the connection is closed, as
            # another connection can get its number.
            answer.cancel()
            await asyncio.wait([answer])

    async def _ready(self) -> None:
        async with asyncio.timeout(READY_SECONDS):
            await wire.read_ready(self._connection)

    async def _carry_out(self, job: _Job) -> None:
        """Sends a document, passes on its answer and waits for "ready".

        Raises:
            wire.BrokenError: The converter hung up or broke protocol.
            OSError: The connection failed or timed out.
        """
        if job.outcome.done():
            return
        try:
            await self._send(job)
            async with asyncio.timeout(ANSWER_SECONDS):
                result = await self._answer(job)
            if job.size is not None:
                await self._ready()
            if result is None:
                _fail(job.outcome, FailedError())
            elif not job.outcome.done():
                job.outcome.set_result(result)
            if job.size is None:
                await self._ready()
        except (OSError, wire.BrokenError) as error:
            # Older converters hang up on an unknown command.
            if job.size is not None or isinstance(error, wire.WrongReplyError):
                self.pictures = False
            raise
        finally:
            _fail(job.outcome, FailedError())
