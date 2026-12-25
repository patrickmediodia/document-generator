"""Reads the entries of a zip file within limits."""

from collections.abc import Iterator, KeysView
import copy
import zipfile

from app import errors
from app.word import refusals

MAX_ENTRIES = 2_000
MAX_EXPANDED_BYTES = 100 * 1024 * 1024
_CHUNK_BYTES = 64 * 1024


class Archive:
    """The entries of one zip file, by their case-insensitive names."""

    def __init__(self, zipped: zipfile.ZipFile) -> None:
        """Checks the zip file's list of entries before reading any of them.

        Raises:
            errors.RefusedError: The entries cannot be accepted.
        """
        self._zipped = zipped
        entries = zipped.infolist()
        if (
            len(entries) > MAX_ENTRIES
            or sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES
        ):
            raise errors.RefusedError(*refusals.TOO_LARGE)
        self._entries = {entry.filename.lower(): entry for entry in entries}
        if len(self._entries) != len(entries):
            raise errors.RefusedError(*refusals.DAMAGED)
        if any(entry.flag_bits & 1 for entry in entries):
            raise errors.RefusedError(*refusals.NOT_WORD)
        methods = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        if any(entry.compress_type not in methods for entry in entries):
            raise errors.RefusedError(*refusals.DAMAGED)

    @property
    def names(self) -> KeysView[str]:
        """The entries' names in lower case, in the order they are stored."""
        return self._entries.keys()

    def size(self, name: str) -> int:
        """Gets the size an entry declares, which reading it verifies.

        Returns:
            The size in bytes.
        """
        return self._entries[name].file_size

    def _chunks(self, name: str, *, past_size: bool = False) -> Iterator[bytes]:
        """Yields an entry's content, verifying its size and checksum.

        Reading in chunks bounds what one call expands, whatever size the
        entry declares.

        Args:
            name: The entry's name in lower case.
            past_size: Looks for content after the declared size, which zipfile
                otherwise leaves unread.

        Raises:
            errors.RefusedError: The entry is not the size it declares.
        """
        entry = self._entries[name]
        size = 0
        opened = entry
        if past_size:
            opened = copy.copy(entry)
            opened.file_size += 1
        with self._zipped.open(opened) as source:
            while chunk := source.read(_CHUNK_BYTES):
                size += len(chunk)
                yield chunk
        if size != entry.file_size:
            raise errors.RefusedError(*refusals.DAMAGED)

    def read(self, name: str) -> bytes:
        """Reads a whole entry.

        Returns:
            The entry's content.

        Raises:
            errors.RefusedError: The entry is missing or damaged.
        """
        if name not in self._entries:
            raise errors.RefusedError(*refusals.DAMAGED)
        return b"".join(self._chunks(name))

    def verify(self, *, past_size: bool = False) -> None:
        """Reads every entry once, to find damage.

        Args:
            past_size: Also finds an entry that holds more than it declares.
        """
        for name in self._entries:
            for _ in self._chunks(name, past_size=past_size):
                pass
