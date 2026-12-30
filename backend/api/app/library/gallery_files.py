"""Stores private, integrity-checked gallery records outside backups."""

from collections.abc import Iterator
import contextlib
import errno
import hashlib
import hmac
import os
import pathlib
import re
import stat
import struct
import typing
import uuid

from app import errors
from app.library import file_folder
from app.library.database import gallery_queue
from app.library.database import operations

_MAX = 25 * 1024**2
_RECIPE = "blank-pdf-1"


@contextlib.contextmanager
def opened(directory: pathlib.Path, *, create: bool = False) -> Iterator[int]:
    """Opens only the private derived folder.

    Yields:
        Its descriptor.
    """
    path = directory / "gallery"
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    folder = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield folder
    finally:
        os.close(folder)


def _digest(
    key: bytes, version: gallery_queue.Version, content: bytes
) -> bytes:
    digest = hmac.new(key, str(version).encode(), "sha256")
    digest.update(content)
    return digest.digest()


class Failure(typing.NamedTuple):
    """How many times the converter failed, and when to try again."""

    attempts: int
    due: float


def valid(pdf: bytes) -> bool:
    """Checks the converter's output boundary.

    Returns:
        True for an in-bounds PDF.
    """
    return pdf.startswith(b"%PDF-") and len(pdf) <= _MAX


def read(
    folder: int, key: bytes, version: gallery_queue.Version
) -> bytes | Failure | None:
    """Checks the recipe, provenance, type and length of a PDF.

    Returns:
        A verified PDF, its retry state, or None.

    Raises:
        OSError: The record cannot be read.
    """
    name = f"{version.identifier}.pdf"
    try:
        descriptor = os.open(name, os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    except OSError as error:
        if error.errno not in (errno.ENOENT, errno.ELOOP):
            raise
        return None
    with os.fdopen(descriptor, "rb") as record:
        status = os.fstat(descriptor)
        if (
            not stat.S_ISREG(status.st_mode)
            or status.st_size > _MAX + 64
            or record.read(32) != hashlib.sha256(key).digest()
        ):
            return None
        expected = record.read(32)
        content = record.read(_MAX + 1)
    if not hmac.compare_digest(expected, _digest(key, version, content)):
        return None
    if valid(content):
        return content
    if len(content) == 9:
        attempts, due = struct.unpack(">Bd", content)
        return Failure(attempts, due)
    return None


def room(folder: int) -> bool:
    """Budgets room for a full staging file, metadata and the library.

    Returns:
        Whether the next job fits.
    """
    disk = os.fstatvfs(folder)
    budget = _MAX + 4 * disk.f_frsize
    if disk.f_bavail * disk.f_frsize < 1024**3 + budget:
        return False
    total = os.fstat(folder).st_blocks * 512
    for name in os.listdir(folder):
        status = os.stat(name, dir_fd=folder, follow_symlinks=False)
        total += max(status.st_size, status.st_blocks * 512)
    return total + budget <= 2 * 1024**3


def stage(
    folder: int,
    key: bytes,
    version: gallery_queue.Version,
    result: bytes | Failure,
) -> None:
    """Flushes a record before taking the publication guard."""
    pdf = result if isinstance(result, bytes) else struct.pack(">Bd", *result)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(
        os.open("stage", flags, 0o600, dir_fd=folder), "wb"
    ) as record:
        record.write(hashlib.sha256(key).digest())
        record.write(_digest(key, version, pdf))
        record.write(pdf)
        record.flush()
        os.fsync(record.fileno())


def publish(folder: int, version: gallery_queue.Version) -> None:
    """Atomically publishes the staged result."""
    os.replace(
        "stage",
        f"{version.identifier}.pdf",
        src_dir_fd=folder,
        dst_dir_fd=folder,
    )
    os.fsync(folder)


def revoke(directory: pathlib.Path, identifier: uuid.UUID) -> None:
    """Invalidates any running lease before the template leaves the gallery.

    Raises:
        StorageError: A live lease could not be invalidated.
    """
    try:
        with (
            opened(directory) as folder,
            contextlib.suppress(FileNotFoundError),
        ):
            os.replace(
                f"{identifier}.lease",
                "retired",
                src_dir_fd=folder,
                dst_dir_fd=folder,
            )
        return
    except OSError:
        # A detached or read-only store may still have a running lease.
        # Retire its generation beside the original database instead.
        pass
    try:
        (directory / "gallery.key").rename(directory / "gallery.retired")
    except FileNotFoundError:
        pass
    except OSError as error:
        raise errors.StorageError(
            "Could not retire the gallery lease."
        ) from error


def claim(folder: int, identifier: uuid.UUID) -> None:
    """Marks the running version while the library is guarded."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    os.close(os.open(f"{identifier}.lease", flags, 0o600, dir_fd=folder))


def _obsolete(folder: int, name: str, tag: bytes) -> bool:
    flags = os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(name, flags, dir_fd=folder)
    try:
        return stat.S_ISREG(os.fstat(descriptor).st_mode) and (
            os.read(descriptor, len(tag)) != tag
        )
    finally:
        os.close(descriptor)


class _InvalidKeyError(OSError):
    """The gallery key is damaged or is a link."""


def sweep(
    folder: int, database: operations.Database, directory: pathlib.Path
) -> None:
    """Reclaims abandoned writes, retired generations and deleted files."""
    retired = False
    tag = None
    try:
        tag = hashlib.sha256(generation(directory)).digest()
    except FileNotFoundError, _InvalidKeyError:
        retired = True
    except OSError:
        # A temporary read failure gives no evidence against live records.
        pass
    for name in os.listdir(folder):
        key, _, kind = name.partition(".")
        owned = re.fullmatch(r"[a-f0-9-]{36}", key)
        with contextlib.suppress(OSError):
            remove = name in ("stage", "retired") or (owned and kind == "lease")
            if owned and kind == "pdf":
                remove = (
                    retired
                    or not gallery_queue.exists(database, key)
                    or (tag is not None and _obsolete(folder, name, tag))
                )
            if remove:
                os.unlink(name, dir_fd=folder)


def invalidate(library: file_folder.FileFolder) -> None:
    """Retires the gallery before a backup replaces the database."""
    try:
        (library.directory / "gallery.key").unlink()
    except FileNotFoundError:
        return
    library.flush()


def _read_key(path: pathlib.Path) -> bytes:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise _InvalidKeyError from error
        raise
    with os.fdopen(descriptor, "rb") as file:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise _InvalidKeyError
        key = file.read(33)
    if len(key) != 32:
        raise _InvalidKeyError
    return key


def generation(directory: pathlib.Path, *, create: bool = False) -> bytes:
    """Reads the private generation key outside the detachable store.

    Returns:
        The key that authenticates records until the next restore.

    Raises:
        FileNotFoundError: The gallery is not initialized.
        _InvalidKeyError: The key is damaged or is a link.
    """
    path = directory / "gallery.key"
    try:
        key = _read_key(path)
    except FileNotFoundError, _InvalidKeyError:
        if not create:
            raise
        (directory / "gallery.retired").unlink(missing_ok=True)
        key = os.urandom(32)
        file_folder.write_whole(path, key)
        file_folder.FileFolder(directory).flush()
    return hmac.digest(key, _RECIPE.encode(), "sha256")
