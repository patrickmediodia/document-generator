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

COMMAND = (sys.executable, "-B", "-m", "app.word.check")
CHECK_SECONDS = 10.0
MAX_RESULT_BYTES = 8 * 1024 * 1024
# The child finds the app package here, as it has no environment.
_DIRECTORY = pathlib.Path(__file__).resolve().parents[1]
_CHUNK_BYTES = 64 * 1024
_ANSWER: pydantic.TypeAdapter[check.Result] = pydantic.TypeAdapter(check.Result)
_LOGGER = logging.getLogger("uvicorn.error")


def _failed() -> errors.RefusedError:
    return errors.RefusedError(
        api_models.ErrorCode.CHECK_FAILED,
        "This document could not be checked. Save it in Word as a new file, "
        "or make it simpler, then upload that file.",
    )


def _cannot_start() -> errors.RefusedError:
    return errors.RefusedError(
        api_models.ErrorCode.SERVER_BUSY,
        "Files cannot be checked just now. Try again in a minute.",
    )


def _parse(output: bytes) -> check.Result:
    try:
        return _ANSWER.validate_json(output, strict=True)
    except pydantic.ValidationError as error:
        # The error quotes the answer, which can hold document content.
        _LOGGER.warning("A check gave an answer in another shape.")
        raise _failed() from error


async def _send(process: asyncio.subprocess.Process, content: bytes) -> None:
    assert process.stdin is not None
    # A process that ends early is judged by how it ended.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        process.stdin.write(content)
        await process.stdin.drain()
    process.stdin.close()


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
            raise _failed()
    return bytes(output)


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

    async def _run(self, content: bytes) -> bytes:
        """Runs the program on one file.

        Returns:
            What it wrote.

        Raises:
            errors.RefusedError: It could not start, took too long, wrote too
                much or did not end well.
        """
        try:
            process = await asyncio.create_subprocess_exec(
                *self._command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env={},
                cwd=_DIRECTORY,
            )
        except OSError as error:
            _LOGGER.warning("A check cannot start: %s", error)
            raise _cannot_start() from error
        self.running.add(process)
        try:
            async with asyncio.timeout(self._seconds):
                _, output = await asyncio.gather(
                    _send(process, content), _receive(process)
                )
                status = await process.wait()
        except TimeoutError as error:
            _LOGGER.warning("A check was stopped at its time limit.")
            raise _failed() from error
        finally:
            await _end(process)
            self.running.discard(process)
        if status == check.SETUP_FAILED_EXIT:
            _LOGGER.warning("A check could not set its limits.")
            raise _cannot_start()
        if status != 0:
            _LOGGER.warning("A check ended with status %d.", status)
            raise _failed()
        return output

    async def check(self, content: bytes) -> check.Accepted:
        """Checks a document.

        Args:
            content: The file.

        Returns:
            Its fields and notices.

        Raises:
            errors.RefusedError: The file cannot be used or checked.
        """
        output = await self._run(content)
        result = await asyncio.to_thread(_parse, output)
        if isinstance(result, check.Refused):
            raise errors.RefusedError(result.code, result.message)
        return result

    async def verify(self) -> None:
        """Checks the built-in sample, to find a program that cannot work.

        Raises:
            RuntimeError: The sample cannot be checked.
        """
        try:
            await self.check(check.sample())
        except errors.RefusedError as error:
            raise RuntimeError(
                f"The built-in sample document cannot be checked: {error}"
            ) from error

    def stop(self) -> None:
        """Ends every running check."""
        for process in self.running:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
