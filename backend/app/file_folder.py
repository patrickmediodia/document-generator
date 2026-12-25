"""Keeps the files of the library in a folder, each named by its SHA-256."""

from collections.abc import Iterator
import contextlib
import hashlib
import os
import pathlib
import shutil
import stat

from app import errors

# Two characters of a fingerprint name the folder that holds its file.
_FOLDERS = tuple(f"{number:02x}" for number in range(256))
# Never follow a link, and never wait for a pipe.
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_CREATE = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW


def _flush(directory: pathlib.Path) -> None:
    """Puts a folder's list of names on the disk."""
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


@contextlib.contextmanager
def _storage_errors() -> Iterator[None]:
    try:
        yield
    except OSError as error:
        raise errors.StorageError(str(error)) from error


def put_copy(source: pathlib.Path, target: pathlib.Path) -> None:
    """Puts a private copy of a file in place, whole or not at all.

    Also flushes it, and the folder, so that it stays through a power cut.
    What is left of an interrupted attempt has the target's name and `.part`.

    Raises:
        StorageError: The copy cannot be written.
    """
    part = target.with_name(f"{target.name}.part")
    with _storage_errors():
        part.unlink(missing_ok=True)
        try:
            with (
                source.open("rb") as original,
                os.fdopen(os.open(part, _CREATE, 0o600), "wb") as copy,
            ):
                shutil.copyfileobj(original, copy)
                copy.flush()
                os.fsync(copy.fileno())
            part.replace(target)
        finally:
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)
        _flush(target.parent)


class FileFolder:
    """The `files` folder of one data directory.

    Attributes:
        directory: The data directory.
    """

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the folder is.

        Args:
            directory: The data directory.
        """
        self.directory = directory.absolute()
        self._root = self.directory / "files"

    def _path(self, sha256: str) -> pathlib.Path:
        return self._root / sha256[:2] / sha256

    def has_files(self) -> bool:
        """Looks for a file, without creating anything.

        Returns:
            True if one of the 256 folders holds something.

        Raises:
            OSError: A folder cannot be read.
        """
        for name in _FOLDERS:
            try:
                with os.scandir(self._root / name) as entries:
                    if next(entries, None) is not None:
                        return True
            except FileNotFoundError:
                continue
        return False

    def create(self) -> None:
        """Creates the data directory and whichever folders are missing.

        Raises:
            OSError: A folder cannot be created or closed to other users.
        """
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._root.mkdir(mode=0o700, exist_ok=True)
        self._root.chmod(0o700)
        for name in _FOLDERS:
            (self._root / name).mkdir(mode=0o700, exist_ok=True)
        _flush(self._root)
        _flush(self.directory)

    def has(self, sha256: str, size: int) -> bool:
        """Looks for a file of the right size, without reading it.

        Returns:
            True if it is there.
        """
        try:
            status = self._path(sha256).lstat()
        except OSError:
            return False
        return stat.S_ISREG(status.st_mode) and status.st_size == size

    def remove_others(self, kept: set[str]) -> None:
        """Searches the 256 folders, and removes every file not to be kept.

        Args:
            kept: The fingerprints of the files that stay.

        Raises:
            StorageError: Something cannot be read or removed.
        """
        with _storage_errors():
            for name in _FOLDERS:
                folder = self._root / name
                others = [p for p in folder.iterdir() if p.name not in kept]
                for path in others:
                    path.unlink()
                if others:
                    _flush(folder)

    def read(self, sha256: str, size: int) -> bytes | None:
        """Reads a file and compares it with its size and fingerprint.

        Returns:
            The file, or None if it is missing, damaged or cannot be read.
        """
        try:
            descriptor = os.open(self._path(sha256), _READ)
            try:
                status = os.fstat(descriptor)
                if not stat.S_ISREG(status.st_mode) or status.st_size != size:
                    return None
                with open(descriptor, "rb", closefd=False) as file:
                    content = file.read()
            finally:
                os.close(descriptor)
        except OSError:
            return None
        if hashlib.sha256(content).hexdigest() != sha256:
            return None
        return content

    def write(self, sha256: str, content: bytes) -> None:
        """Puts a file in place, whole or not at all.

        It stays through a power cut only after `flush_folder`.

        Raises:
            StorageError: The file cannot be written.
        """
        path = self._path(sha256)
        part = path.with_name(f"{sha256}.part")
        with _storage_errors():
            part.unlink(missing_ok=True)
            try:
                with os.fdopen(os.open(part, _CREATE, 0o600), "wb") as file:
                    file.write(content)
                    file.flush()
                    os.fsync(file.fileno())
                part.replace(path)
            finally:
                # Still there only after a failure. Nobody else removes it if
                # the file that it repairs stays in use.
                with contextlib.suppress(OSError):
                    part.unlink(missing_ok=True)

    def flush_folder(self, sha256: str) -> None:
        """Puts on the disk that a file is there, or that it is gone.

        Raises:
            StorageError: The folder cannot be flushed.
        """
        with _storage_errors():
            _flush(self._path(sha256).parent)

    def remove(self, sha256: str) -> None:
        """Removes a file, and what was left of writing it, if they are there.

        The removal stays through a power cut only after `flush_folder`.

        Raises:
            StorageError: Something cannot be removed.
        """
        path = self._path(sha256)
        with _storage_errors():
            path.with_name(f"{sha256}.part").unlink(missing_ok=True)
            path.unlink(missing_ok=True)
