"""Runs each check and filling of a document in a new process."""

import asyncio
import contextlib
import logging
import pathlib
import sys
from typing import NamedTuple

import pydantic

from app import api_models
from app import errors
from app.word import fill
from app.word import isolated
from app.word import results
from app.word import sample
from app.word.filling import order

COMMAND = (sys.executable, "-B", "-m", "app.word.check")
FILL_COMMAND = (sys.executable, "-B", "-m", "app.word.fill")
CHECK_SECONDS = 10.0
_LOGGER = logging.getLogger("uvicorn.error")


_FAILED = (
    api_models.ErrorCode.CHECK_FAILED,
    (
        "This document could not be checked. Save it in Word as a new file, "
        "or make it simpler, then upload that file."
    ),
)
_NOT_FILLED = (
    api_models.ErrorCode.CHECK_FAILED,
    (
        "This document could not be filled. Shorten the answers, or make the "
        "document simpler in Word and upload it again."
    ),
)
_CANNOT_CHECK = (
    api_models.ErrorCode.SERVER_BUSY,
    "Files cannot be checked just now. Try again in a minute.",
)
_CANNOT_FILL = (
    api_models.ErrorCode.SERVER_BUSY,
    "Documents cannot be filled just now. Try again in a minute.",
)
_Failure = tuple[api_models.ErrorCode, str]


class _Refusals(NamedTuple):
    """What to say when a process does not do its work."""

    failed: _Failure
    unstarted: _Failure


_UPLOAD = _Refusals(_FAILED, _CANNOT_CHECK)
_FILLING = _Refusals(_NOT_FILLED, _CANNOT_FILL)


# The child finds the app package here, as it has no environment.
_APP_PARENT = pathlib.Path(__file__).resolve().parents[1]


async def _start(
    command: tuple[str, ...], unstarted: _Failure
) -> asyncio.subprocess.Process:
    """Starts a document program with pipes and an empty environment.

    Returns:
        The process.

    Raises:
        errors.RefusedError: It cannot start.
    """
    try:
        return await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={},
            cwd=_APP_PARENT,
        )
    except OSError as error:
        _LOGGER.warning("A document process cannot start: %s", error)
        raise errors.RefusedError(*unstarted) from error


async def _send(process: asyncio.subprocess.Process, content: bytes) -> None:
    assert process.stdin is not None
    # A process that ends early is judged by how it ended.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        process.stdin.write(content)
        await process.stdin.drain()
    process.stdin.close()


MAX_RESULT_BYTES = 8 * 1024 * 1024
# A file of 10 MB with 5 million characters added to it, and room to spare.
MAX_DOCUMENT_BYTES = 48 * 1024 * 1024
_CHUNK_BYTES = 64 * 1024


async def _receive(
    process: asyncio.subprocess.Process, limit: int, failure: _Failure
) -> bytes:
    """Reads the answer up to the size limit.

    Returns:
        The answer.

    Raises:
        errors.RefusedError: The answer is too large.
    """
    assert process.stdout is not None
    output = bytearray()
    while chunk := await process.stdout.read(_CHUNK_BYTES):
        output += chunk
        if len(output) > limit:
            raise errors.RefusedError(*failure)
    return bytes(output)


async def _converse(
    process: asyncio.subprocess.Process,
    content: bytes,
    seconds: float,
    limit: int,
    failure: _Failure,
) -> tuple[bytes, int]:
    """Gives the process the file and waits for it to answer and end.

    Returns:
        What it wrote, and its exit status.

    Raises:
        errors.RefusedError: It took too long or wrote too much.
    """
    try:
        async with asyncio.timeout(seconds):
            _, output = await asyncio.gather(
                _send(process, content), _receive(process, limit, failure)
            )
            return output, await process.wait()
    except TimeoutError as error:
        _LOGGER.warning("A document process was stopped at its time limit.")
        raise errors.RefusedError(*failure) from error


async def _end(process: asyncio.subprocess.Process) -> None:
    """Kills a process that is still running and collects it."""
    if process.returncode is None:
        # It can end between the test above and the signal.
        with contextlib.suppress(ProcessLookupError):
            process.kill()
    assert process.stdout is not None
    # Waiting does not finish while the pipe holds unread output.
    while await process.stdout.read(_CHUNK_BYTES):
        pass
    await process.wait()


def _require_success(status: int, refusals: _Refusals) -> None:
    """Judges how the process ended.

    Raises:
        errors.RefusedError: It could not set its limits or did not end well.
    """
    if status == isolated.SETUP_FAILED_EXIT:
        _LOGGER.warning("A document process could not set its limits.")
        raise errors.RefusedError(*refusals.unstarted)
    if status != 0:
        _LOGGER.warning("A document process ended with status %d.", status)
        raise errors.RefusedError(*refusals.failed)


def _parse(output: bytes, failure: _Failure) -> results.Result:
    """Reads an answer, if it has the expected shape.

    Returns:
        The answer.

    Raises:
        errors.RefusedError: It has another shape.
    """
    adapter: pydantic.TypeAdapter[results.Result] = pydantic.TypeAdapter(
        results.Result
    )
    try:
        return adapter.validate_json(output, strict=True)
    except pydantic.ValidationError as error:
        # The error quotes the answer, which can hold document content.
        _LOGGER.warning("A document process answered in another shape.")
        raise errors.RefusedError(*failure) from error


class Checker:
    """Checks and fills documents, each in a process of its own."""

    def __init__(
        self,
        command: tuple[str, ...] = COMMAND,
        seconds: float = CHECK_SECONDS,
        fill_command: tuple[str, ...] = FILL_COMMAND,
    ) -> None:
        """Sets the programs and their time limit.

        Args:
            command: The checking program and its arguments.
            seconds: How long one process can take.
            fill_command: The filling program and its arguments.
        """
        self._command = command
        self._seconds = seconds
        self._fill_command = fill_command

    async def _run(
        self,
        command: tuple[str, ...],
        data: bytes,
        limit: int,
        refusals: _Refusals,
    ) -> bytes:
        """Runs one program on some input.

        Returns:
            What it wrote.

        Raises:
            errors.RefusedError: It cannot run, or did not end well.
        """
        process = await _start(command, refusals.unstarted)
        try:
            output, status = await _converse(
                process, data, self._seconds, limit, refusals.failed
            )
        finally:
            await _end(process)
        _require_success(status, refusals)
        return output

    async def _accepted(
        self, content: bytes, refusals: _Refusals
    ) -> results.Accepted:
        """Runs the checking program.

        Returns:
            What it found.

        Raises:
            errors.RefusedError: The file cannot be used, or the run failed.
        """
        output = await self._run(
            self._command, content, MAX_RESULT_BYTES, refusals
        )
        result = await asyncio.to_thread(_parse, output, refusals.failed)
        if isinstance(result, results.Refused):
            raise errors.RefusedError(result.code, result.message)
        return result

    async def check(self, content: bytes) -> results.Accepted:
        """Checks an uploaded document.

        Args:
            content: The file.

        Returns:
            Its fields and notices, and what filling needs.

        Raises:
            errors.RefusedError: The file cannot be used or checked.
        """
        return await self._accepted(content, _UPLOAD)

    async def find_fields(self, content: bytes) -> results.Accepted:
        """Checks a stored document again, to fill it.

        Args:
            content: The file.

        Returns:
            Its fields, and what filling needs.

        Raises:
            errors.RefusedError: The file cannot be used or filled.
        """
        return await self._accepted(content, _FILLING)

    async def fill(self, content: bytes, written: order.Order) -> bytes:
        """Fills a document that has been checked.

        Args:
            content: The file.
            written: What to fill it with.

        Returns:
            The filled package.

        Raises:
            errors.RefusedError: The file cannot be used or filled.
        """
        data = await asyncio.to_thread(fill.request, content, written)
        output = await self._run(
            self._fill_command, data, MAX_DOCUMENT_BYTES, _FILLING
        )
        if output.startswith(b"PK"):
            return output
        result = _parse(output, _NOT_FILLED)
        if isinstance(result, results.Refused):
            raise errors.RefusedError(result.code, result.message)
        raise errors.RefusedError(*_NOT_FILLED)

    async def verify(self) -> None:
        """Checks and fills the built-in sample, to find a broken program.

        Raises:
            RuntimeError: The sample cannot be checked or filled.
        """
        try:
            await self.check(sample.build())
            await self._run(
                self._fill_command,
                fill.sample_request(),
                MAX_DOCUMENT_BYTES,
                _FILLING,
            )
        except errors.RefusedError as error:
            raise RuntimeError(
                f"The built-in sample cannot be checked and filled: {error}"
            ) from error
