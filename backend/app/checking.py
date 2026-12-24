"""Runs each document check in a new process, and trusts none of its answer."""

import asyncio
import contextlib
import logging
import pathlib
import sys

import pydantic

from app import api_models
from app import errors
from app.word import check
from app.word import results
from app.word import sample

COMMAND = (sys.executable, "-B", "-m", "app.word.check")
CHECK_SECONDS = 10.0
_LOGGER = logging.getLogger("uvicorn.error")


_FAILED = (
    api_models.ErrorCode.CHECK_FAILED,
    (
        "This document could not be checked. Save it in Word as a new file, "
        "or make it simpler, then upload that file."
    ),
)
_CANNOT_START = (
    api_models.ErrorCode.SERVER_BUSY,
    "Files cannot be checked just now. Try again in a minute.",
)


async def _start(command: tuple[str, ...]) -> asyncio.subprocess.Process:
    """Starts the checking program with pipes and an empty environment.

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
            # The child finds the app package here, as it has no environment.
            cwd=pathlib.Path(__file__).resolve().parents[1],
        )
    except OSError as error:
        _LOGGER.warning("A check cannot start: %s", error)
        raise errors.RefusedError(*_CANNOT_START) from error


async def _send(process: asyncio.subprocess.Process, content: bytes) -> None:
    assert process.stdin is not None
    # A process that ends early is judged by how it ended.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        process.stdin.write(content)
        await process.stdin.drain()
    process.stdin.close()


MAX_RESULT_BYTES = 8 * 1024 * 1024
_CHUNK_BYTES = 64 * 1024


async def _receive(process: asyncio.subprocess.Process) -> bytes:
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
        if len(output) > MAX_RESULT_BYTES:
            raise errors.RefusedError(*_FAILED)
    return bytes(output)


async def _converse(
    process: asyncio.subprocess.Process, content: bytes, seconds: float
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
                _send(process, content), _receive(process)
            )
            return output, await process.wait()
    except TimeoutError as error:
        _LOGGER.warning("A check was stopped at its time limit.")
        raise errors.RefusedError(*_FAILED) from error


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


def _require_success(status: int) -> None:
    """Judges how the process ended.

    Raises:
        errors.RefusedError: It could not set its limits or did not end well.
    """
    if status == check.SETUP_FAILED_EXIT:
        _LOGGER.warning("A check could not set its limits.")
        raise errors.RefusedError(*_CANNOT_START)
    if status != 0:
        _LOGGER.warning("A check ended with status %d.", status)
        raise errors.RefusedError(*_FAILED)


def _parse(output: bytes) -> results.Result:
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
        _LOGGER.warning("A check gave an answer in another shape.")
        raise errors.RefusedError(*_FAILED) from error


class Checker:
    """Checks documents, each in a process of its own."""

    def __init__(
        self,
        command: tuple[str, ...] = COMMAND,
        seconds: float = CHECK_SECONDS,
    ) -> None:
        """Sets the checking program and its time limit.

        Args:
            command: The program and its arguments.
            seconds: How long one check can take.
        """
        self._command = command
        self._seconds = seconds
        self.running: set[asyncio.subprocess.Process] = set()

    async def check(self, content: bytes) -> results.Accepted:
        """Checks a document.

        Args:
            content: The file.

        Returns:
            Its fields and notices.

        Raises:
            errors.RefusedError: The file cannot be used or checked.
        """
        process = await _start(self._command)
        self.running.add(process)
        try:
            output, status = await _converse(process, content, self._seconds)
        finally:
            await _end(process)
            self.running.discard(process)
        _require_success(status)
        result = await asyncio.to_thread(_parse, output)
        if isinstance(result, results.Refused):
            raise errors.RefusedError(result.code, result.message)
        return result

    async def verify(self) -> None:
        """Checks the built-in sample, to find a program that cannot work.

        Raises:
            RuntimeError: The sample cannot be checked.
        """
        try:
            await self.check(sample.build())
        except errors.RefusedError as error:
            raise RuntimeError(
                f"The built-in sample document cannot be checked: {error}"
            ) from error

    def stop(self) -> None:
        """Ends every running check."""
        for process in self.running:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
