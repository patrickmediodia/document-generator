"""Runs a program in a new process, within limits of time and output."""

import asyncio
import contextlib
import pathlib

_CHUNK_BYTES = 64 * 1024


class StartError(Exception):
    """The program cannot start."""


class TimeLimitError(Exception):
    """The process took too long."""


class OutputLimitError(Exception):
    """The process wrote too much."""


async def _start(
    command: tuple[str, ...], directory: pathlib.Path
) -> asyncio.subprocess.Process:
    """Starts a program with pipes and an empty environment.

    Returns:
        The process.

    Raises:
        StartError: It cannot start.
    """
    try:
        return await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={},
            cwd=directory,
        )
    except OSError as error:
        raise StartError(str(error)) from error


async def _send(process: asyncio.subprocess.Process, content: bytes) -> None:
    assert process.stdin is not None
    # A process that ends early is judged by how it ended.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        process.stdin.write(content)
        await process.stdin.drain()
    process.stdin.close()


async def _receive(process: asyncio.subprocess.Process, limit: int) -> bytes:
    """Reads the output up to the size limit.

    Returns:
        The output.

    Raises:
        OutputLimitError: It is too large.
    """
    assert process.stdout is not None
    output = bytearray()
    while chunk := await process.stdout.read(_CHUNK_BYTES):
        output += chunk
        if len(output) > limit:
            raise OutputLimitError
    return bytes(output)


async def _converse(
    process: asyncio.subprocess.Process,
    content: bytes,
    seconds: float,
    limit: int,
) -> tuple[bytes, int]:
    """Gives the process its input and waits for it to answer and end.

    Returns:
        What it wrote, and its exit status.

    Raises:
        TimeLimitError: It took too long.
        OutputLimitError: It wrote too much.
    """
    try:
        async with asyncio.timeout(seconds):
            _, output = await asyncio.gather(
                _send(process, content), _receive(process, limit)
            )
            return output, await process.wait()
    except TimeoutError as error:
        raise TimeLimitError from error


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


async def run(
    command: tuple[str, ...],
    content: bytes,
    *,
    directory: pathlib.Path,
    seconds: float,
    max_output_bytes: int,
) -> tuple[bytes, int]:
    """Runs a program on some input. No process is left running.

    Args:
        command: The program and its arguments.
        content: What it reads from standard input.
        directory: Where it starts.
        seconds: How long it can take.
        max_output_bytes: How much it can write to standard output.

    Returns:
        What it wrote, and its exit status.

    Raises:
        StartError: It cannot start.
        TimeLimitError: It took too long.
        OutputLimitError: It wrote too much.
    """
    process = await _start(command, directory)
    try:
        return await _converse(process, content, seconds, max_output_bytes)
    finally:
        await _end(process)
