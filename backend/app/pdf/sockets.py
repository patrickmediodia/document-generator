"""Listens in a converter's folder, and keeps one connection there at a time."""

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
import logging
import pathlib
import socket

from app.pdf import wire

SOCKET_NAME = "converter.sock"
# How long a folder stays taken after its connection has ended. A converter
# that the app hangs up on first ends what its document may have left behind,
# and tries again after half a second.
_SETTLE_SECONDS = 0.4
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
        listener.listen()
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


async def serve(
    listener: socket.socket,
    hold: Callable[[socket.socket], Awaitable[None]],
) -> None:
    """Accepts a connection, and closes any other while it is held.

    Args:
        listener: The folder's socket.
        hold: Talks over a connection until it ends.
    """
    loop = asyncio.get_running_loop()
    held: asyncio.Task[None] | None = None
    try:
        while True:
            connection, _ = await loop.sock_accept(listener)
            if held is None or held.done():
                held = asyncio.create_task(_keep(connection, hold))
            else:
                connection.close()
    finally:
        if held is not None:
            held.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await held
