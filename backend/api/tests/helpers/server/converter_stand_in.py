"""Plays a converter on the app's socket, doing only what a test says."""

import asyncio
from collections.abc import Iterator
import contextlib
import pathlib
import socket
import tempfile
import threading
import time
import types
from typing import Self
from unittest import mock

from app.processing.pdf import dispatcher

PDF = b"%PDF-1.7 an invented page"
# Longer than the app keeps a folder after closing its connection.
_RECONNECT_SECONDS = 0.6
_SILENCE_SECONDS = 5.0


class StandIn:
    """One converter's side of the conversation, over a real socket."""

    def __init__(self, folder: pathlib.Path) -> None:
        """Sets the folder whose socket it connects to."""
        self._path = folder / "converter.sock"
        self._connection: socket.socket | None = None

    async def connect(self, *, ready: bool = True) -> Self:
        """Connects, and says that it is ready unless told otherwise.

        Returns:
            Itself.
        """
        self.close()
        connection = socket.socket(socket.AF_UNIX)
        connection.setblocking(False)
        await asyncio.get_running_loop().sock_connect(
            connection, str(self._path)
        )
        self._connection = connection
        if ready:
            await self.send(b"ready\n")
        return self

    def close(self) -> None:
        """Hangs up, if connected."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    async def reconnect(self) -> Self:
        """Connects again, as a converter does after a connection ended.

        Returns:
            Itself.
        """
        self.close()
        await asyncio.sleep(_RECONNECT_SECONDS)
        return await self.connect()

    async def send(self, data: bytes) -> None:
        """Sends bytes as they are."""
        assert self._connection is not None
        await asyncio.get_running_loop().sock_sendall(self._connection, data)

    async def _receive(self, length: int) -> bytes:
        """Reads what has come, or waits for it.

        It waits by the real clock, so that a test fails instead of hanging,
        also when its loop's time stands still.

        Returns:
            At most that many bytes, or nothing if the app hung up.

        Raises:
            TimeoutError: Nothing came.
        """
        assert self._connection is not None
        deadline = time.monotonic() + _SILENCE_SECONDS
        while time.monotonic() < deadline:
            try:
                return self._connection.recv(length)
            except BlockingIOError:
                await asyncio.sleep(0)
        raise TimeoutError("The app sent nothing.")

    async def read_line(self) -> bytes:
        """Reads one line.

        Returns:
            The line without its end, or nothing if the app hung up.
        """
        line = bytearray()
        while not line.endswith(b"\n"):
            part = await self._receive(1)
            if not part:
                return b""
            line += part
        return bytes(line[:-1])

    async def read_document(
        self, *, size: tuple[int, int] | None = None
    ) -> bytes:
        """Reads the next request to convert.

        Returns:
            The document.
        """
        word, digits, *dimensions = (await self.read_line()).split()
        if size is None:
            assert word == b"convert" and not dimensions
        else:
            assert word == b"picture" and tuple(map(int, dimensions)) == size
        document = bytearray()
        while len(document) < int(digits):
            part = await self._receive(int(digits) - len(document))
            assert part
            document += part
        return bytes(document)

    async def answer(self, pdf: bytes = PDF) -> None:
        """Gives a PDF, then says that it is ready again."""
        await self.send(b"done %d\n" % len(pdf) + pdf + b"ready\n")

    async def fail(self) -> None:
        """Says that there is no PDF, then that it is ready again."""
        await self.send(b"failed\nready\n")

    async def app_hung_up(self) -> bool:
        """Waits until the app closes the connection.

        Returns:
            True once it has, without having sent anything more.
        """
        try:
            return await self._receive(1) == b""
        except ConnectionResetError:
            return True


def _convert_all(connection: socket.socket) -> None:
    with connection.makefile("rb") as requests:
        for line in requests:
            if line == b"stop\n":
                continue
            word, length, *_ = line.split()
            requests.read(int(length))
            converted = b"done %d\n" % len(PDF) + PDF
            answer = converted if word == b"convert" else b"failed\n"
            connection.sendall(answer + b"ready\n")


@contextlib.contextmanager
def converting(folder: pathlib.Path) -> Iterator[None]:
    """Answers each PDF request and refuses pictures, from its own thread.

    For tests whose requests are not asynchronous. The app has to listen in the
    folder already, and notices the converter a moment after this begins.
    """
    with socket.socket(socket.AF_UNIX) as connection:
        connection.connect(str(folder / "converter.sock"))
        connection.sendall(b"ready\n")
        thread = threading.Thread(target=_convert_all, args=(connection,))
        thread.start()
        try:
            yield
        finally:
            # Ends the thread's wait for the next document.
            connection.shutdown(socket.SHUT_RDWR)
            thread.join()


@contextlib.contextmanager
def connected(folder: pathlib.Path) -> Iterator[None]:
    """Is converting() once the app has taken the converter.

    Not for a test that runs the app on its own event loop.

    Raises:
        TimeoutError: The app did not take it.
    """
    taken = threading.Event()
    join = dispatcher.Dispatcher.join

    def notice[Converter](
        turns: dispatcher.Dispatcher[Converter], converter: Converter
    ) -> None:
        join(turns, converter)
        taken.set()

    with (
        mock.patch.object(dispatcher.Dispatcher, "join", notice),
        converting(folder),
    ):
        if not taken.wait(_SILENCE_SECONDS):
            raise TimeoutError("The app took no converter.")
        yield


class Folders:
    """Short temporary folders for sockets, whose names have a length limit."""

    def __init__(self, count: int) -> None:
        """Makes the folders."""
        self._root = tempfile.TemporaryDirectory(prefix="docgen-")
        root = pathlib.Path(self._root.name)
        self.paths = tuple(root / str(number) for number in range(count))
        for path in self.paths:
            path.mkdir()

    def __enter__(self) -> Self:
        """Gives the folders.

        Returns:
            Itself.
        """
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: types.TracebackType | None,
    ) -> None:
        """Removes the folders."""
        self._root.cleanup()
