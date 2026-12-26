"""Keeps the files of the library in a folder, each named by its SHA-256."""

from collections.abc import Iterable, Iterator
import contextlib
import hashlib
import os
import pathlib
import re
import shutil
import stat
import typing

from app import errors

# Two characters of a fingerprint name the folder that holds its file.
_FOLDERS = tuple(f"{number:02x}" for number in range(256))
_FINGERPRINT = re.compile(r"[0-9a-f]{64}")
# The ending of a file that is being written.
_PART = ".part"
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


@contextlib.contextmanager
def staged_copy(
    source: pathlib.Path, target: pathlib.Path
) -> Iterator[pathlib.Path]:
    """Writes and flushes a private copy of a file beside its target.

    The block may look at the copy, then put it in place with `put_in_place`.
    Otherwise it is removed when the block ends. What is left of an interrupted
    attempt has the target's name and `.part`.

    Yields:
        The copy.

    Raises:
        StorageError: The copy cannot be written.
    """
    part = target.with_name(f"{target.name}.part")
    try:
        with _storage_errors():
            part.unlink(missing_ok=True)
            with (
                source.open("rb") as original,
                os.fdopen(os.open(part, _CREATE, 0o600), "wb") as copy,
            ):
                shutil.copyfileobj(original, copy)
                copy.flush()
                os.fsync(copy.fileno())
        yield part
    finally:
        # Looking at a database with a write-ahead log makes two more files.
        for suffix in ("", "-wal", "-shm"):
            with contextlib.suppress(OSError):
                part.with_name(f"{part.name}{suffix}").unlink(missing_ok=True)


def put_in_place(copy: pathlib.Path, target: pathlib.Path) -> None:
    """Renames a staged copy to its target, and flushes the folder.

    The target is the old file or the whole new one, also through a power cut.

    Raises:
        StorageError: The copy cannot be renamed. The target is as it was.
        UnflushedError: The copy is in place, but the folder cannot be flushed.
    """
    with _storage_errors():
        copy.replace(target)
    try:
        _flush(target.parent)
    except OSError as error:
        raise errors.UnflushedError(str(error)) from error


def put_copy(source: pathlib.Path, target: pathlib.Path) -> None:
    """Puts a private copy of a file in place, whole or not at all.

    Raises:
        StorageError: The copy cannot be written.
    """
    with staged_copy(source, target) as part:
        put_in_place(part, target)


def write_whole(path: pathlib.Path, content: bytes) -> None:
    """Puts a private file in place, whole or not at all.

    It stays through a power cut only once its folder is flushed.

    Raises:
        StorageError: The file cannot be written.
    """
    part = path.with_name(f"{path.name}{_PART}")
    with _storage_errors():
        part.unlink(missing_ok=True)
        try:
            with os.fdopen(os.open(part, _CREATE, 0o600), "wb") as file:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())
            part.replace(path)
        finally:
            # Still there only after a failure.
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)


class Found(typing.NamedTuple):
    """What a search of the folders found.

    Attributes:
        files: The fingerprints of the files.
        parts: Those of the files that were being written.
    """

    files: set[str]
    parts: set[str]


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

    def _part(self, sha256: str) -> pathlib.Path:
        return self._path(f"{sha256}{_PART}")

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

    def flush(self) -> None:
        """Puts on the disk which database the data directory holds.

        Raises:
            StorageError: The directory cannot be flushed.
        """
        with _storage_errors():
            _flush(self.directory)

    def found(self) -> Found:
        """Searches the 256 folders for what the app writes there.

        Anything else is left out: other names, folders, and a file in the
        folder of another fingerprint.

        Returns:
            What is there.

        Raises:
            StorageError: A folder cannot be read.
        """
        files: set[str] = set()
        parts: set[str] = set()
        with _storage_errors():
            for name in _FOLDERS:
                # A full disk may have kept a start from making it.
                with (
                    contextlib.suppress(FileNotFoundError),
                    os.scandir(self._root / name) as entries,
                ):
                    for entry in entries:
                        sha256 = entry.name.removesuffix(_PART)
                        if (
                            _FINGERPRINT.fullmatch(sha256)
                            and sha256.startswith(name)
                            and not entry.is_dir(follow_symlinks=False)
                        ):
                            whole = sha256 == entry.name
                            (files if whole else parts).add(sha256)
        return Found(files, parts)

    def free_bytes(self) -> int:
        """Reads how much room the library has on its disks.

        The `files` folder may be a link to another disk than the database's.

        Returns:
            What the app can still write on the fuller of the two.

        Raises:
            StorageError: The system does not say.
        """
        folders = (self.directory, self._root)
        with _storage_errors():
            return min(shutil.disk_usage(folder).free for folder in folders)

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
        write_whole(self._path(sha256), content)

    def flush_folders(self, files: Iterable[str]) -> None:
        """Flushes the folder of each file, each folder once.

        Raises:
            StorageError: A folder cannot be flushed.
        """
        folders = {sha256[:2]: sha256 for sha256 in files}
        for sha256 in folders.values():
            self.flush_folder(sha256)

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
        self.remove_part(sha256)
        with _storage_errors():
            self._path(sha256).unlink(missing_ok=True)

    def remove_part(self, sha256: str) -> None:
        """Removes what was left of writing a file. The file itself stays.

        Raises:
            StorageError: It cannot be removed.
        """
        with _storage_errors():
            self._part(sha256).unlink(missing_ok=True)
