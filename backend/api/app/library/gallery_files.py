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

from app.library import gallery_generation
from app.library import gallery_ownership
from app.library.database import gallery_queue
from app.library.database import operations

_MAX = 25 * 1024**2


@contextlib.contextmanager
def opened(directory: pathlib.Path, *, create: bool = False) -> Iterator[int]:
    """Opens only the private derived folder.

    Yields:
        Its descriptor.
    """
    path = directory / "gallery"
    if create:
        gallery_ownership.initialize(directory)
    folder = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        gallery_ownership.verify(directory, folder)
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


def _size(folder: int, name: str) -> int:
    status = os.stat(name, dir_fd=folder, follow_symlinks=False)
    return max(status.st_size, status.st_blocks * 512)


class Budget:
    """Accounts for gallery writes during one exclusive preparation pass."""

    def __init__(self, folder: int) -> None:
        """Counts existing records once while holding the installation slot."""
        self.folder = folder
        self._used = sum(_size(folder, name) for name in os.listdir(folder))

    def room(self) -> bool:
        """Returns whether a full staged record fits above the reserve."""
        disk = os.fstatvfs(self.folder)
        budget = _MAX + 64 + 8 * disk.f_frsize
        total = self._used + os.fstat(self.folder).st_blocks * 512
        return (
            disk.f_bavail * disk.f_frsize >= 1024**3 + budget
            and total + budget <= 2 * 1024**3
        )

    def charge(self) -> None:
        """Counts staging before rename, leaving credits to the next pass."""
        self._used += _size(self.folder, "stage")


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
    gallery_generation.retire(directory)


def release(folder: int, identifier: uuid.UUID) -> None:
    """Frees abandoned files before another job can take the slot."""
    for name in (f"{identifier}.lease", "stage", "retired"):
        with contextlib.suppress(FileNotFoundError):
            os.unlink(name, dir_fd=folder)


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


def _tag(directory: pathlib.Path) -> bytes | None:
    try:
        return hashlib.sha256(gallery_generation.generation(directory)).digest()
    except FileNotFoundError, gallery_generation.InvalidKeyError:
        return b""
    except OSError:
        # A temporary read failure gives no evidence against live records.
        return None


def sweep(
    folder: int, database: operations.Database, directory: pathlib.Path
) -> None:
    """Reclaims abandoned writes, retired generations and deleted files.

    Raises:
        OSError: An interrupted job still holds the staging slot.
    """
    blocked = False
    tag = _tag(directory)
    for name in os.listdir(folder):
        key, _, kind = name.partition(".")
        owned = re.fullmatch(r"[a-f0-9-]{36}", key)
        if name in ("stage", "retired") or (owned and kind == "lease"):
            try:
                os.unlink(name, dir_fd=folder)
            except OSError:
                blocked = True
        elif owned and kind == "pdf":
            with contextlib.suppress(OSError):
                if (
                    tag == b""
                    or not gallery_queue.exists(database, key)
                    or (tag is not None and _obsolete(folder, name, tag))
                ):
                    os.unlink(name, dir_fd=folder)
    if blocked:
        raise OSError("Gallery staging slot unavailable.")
