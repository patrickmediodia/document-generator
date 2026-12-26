"""Listens in a converter's folder, and keeps one connection there at a time."""

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
import logging
import pathlib
import socket

from app.processing.pdf import wire

SOCKET_NAME = "converter.sock"
# How long a folder stays taken after its connection has ended. A converter
# that the app hangs up on first ends what its document may have left behind,
# and tries again after half a second.
_SETTLE_SECONDS = 0.4
# Rests after refusing a connection, and after an error of accepting. Without
# them, whoever connects again and again would leave no time for other work.
_REFUSAL_SECONDS = 0.05
_ACCEPT_RETRY_SECONDS = 1.0
_LOGGER = logging.getLogger("uvicorn.error")


def listen(folder: pathlib.Path) -> socket.socket:
    """Makes the socket of a folder, open to the app's own user only.

    A converter runs as that user. The folder's rights are set too.

    Args:
        folder: A folder that only the app writes to, shared with a converter.

    Returns:
        The listening socket.

    Raises:
        OSError: The folder or the disk does not allow it.
    """
    folder.chmod(0o700)
    path = folder / SOCKET_NAME
    path.unlink(missing_ok=True)
    listener = socket.socket(socket.AF_UNIX)
    try:
        listener.bind(str(path))
        # Nobody can connect before it listens.
        path.chmod(0o600)
        # Few can wait: what is left of a document must not queue up ahead of
        # the converter.
        listener.listen(1)
        listener.setblocking(False)
    except OSError:
        listener.close()
        raise
    return listener


async def _keep(
    connection: socket.socket,
    hold: Callable[[socket.socket], Awaitable[None]],
) -> None:
    with connection:
        try:
            await hold(connection)
        except (wire.BrokenError, OSError) as error:
            # Its kind only, as nothing of a document may reach the log.
            _LOGGER.warning(
                "A converter's connection ended: %s.", type(error).__name__
            )
    await asyncio.sleep(_SETTLE_SECONDS)


async def _accept(listener: socket.socket) -> socket.socket:
    """Waits for the next connection, through any error of accepting.

    Returns:
        The connection.
    """
    loop = asyncio.get_running_loop()
    while True:
        try:
            connection, _ = await loop.sock_accept(listener)
        except OSError as error:
            _LOGGER.warning("A converter cannot connect: %s.", error.strerror)
            await asyncio.sleep(_ACCEPT_RETRY_SECONDS)
        else:
            return connection


async def serve(
    listener: socket.socket,
    hold: Callable[[socket.socket], Awaitable[None]],
) -> None:
    """Accepts a connection, and closes any other while it is held.

    Args:
        listener: The folder's socket.
        hold: Talks over a connection until it ends.
    """
    held: asyncio.Task[None] | None = None
    try:
        while True:
            connection = await _accept(listener)
            if held is None or held.done():
                held = asyncio.create_task(_keep(connection, hold))
            else:
                connection.close()
                await asyncio.sleep(_REFUSAL_SECONDS)
    finally:
        if held is not None:
            held.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await held
