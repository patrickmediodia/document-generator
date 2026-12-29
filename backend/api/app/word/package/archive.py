"""Reads the entries of a zip file within limits."""

from collections.abc import Iterator, KeysView
import copy
import zipfile

from app import errors
from app.word import refusals

MAX_ENTRIES = 2_000
MAX_EXPANDED_BYTES = 100 * 1024 * 1024
_CHUNK_BYTES = 64 * 1024


def _is_plain(name: str) -> bool:
    """Tells whether an entry's name can be read in one way only.

    Returns:
        True if it has no backslash and no empty, "." or ".." step. A folder's
        name ends in "/".
    """
    steps = name.removesuffix("/").split("/")
    return "\\" not in name and not any(s in ("", ".", "..") for s in steps)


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
        # LibreOffice takes some other spellings for the plain name, and no
        # rule would see such an entry.
        if not all(_is_plain(entry.filename) for entry in entries):
            raise errors.RefusedError(*refusals.DAMAGED)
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

    def _chunks(self, name: str) -> Iterator[bytes]:
        """Yields an entry's content, verifying its size and checksum.

        Reading in chunks bounds what one call expands, whatever size the
        entry declares. zipfile stops at that size, so it is told one byte
        more, which shows an entry that holds more.

        Raises:
            errors.RefusedError: The entry is not the size it declares.
        """
        entry = self._entries[name]
        size = 0
        longer = copy.copy(entry)
        longer.file_size += 1
        with self._zipped.open(longer) as source:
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

    def start(self, name: str, length: int) -> bytes:
        """Reads how an entry starts, without expanding the rest.

        Returns:
            Its first bytes, at most as many as asked for.
        """
        with self._zipped.open(self._entries[name]) as source:
            return source.read(length)

    def verify(self) -> None:
        """Reads every entry once, to find damage."""
        for name in self._entries:
            for _ in self._chunks(name):
                pass
