"""Manages the gallery generation beside the library database."""

import errno
import hmac
import os
import pathlib
import stat

from app import errors
from app.library import file_folder
from app.library import gallery_ownership

_RECIPE = "uploaded-pdf-3"


def retire(directory: pathlib.Path) -> None:
    """Invalidates outstanding leases even if the store is detached.

    Raises:
        StorageError: The current generation cannot be retired.
    """
    try:
        if gallery_ownership.owner(directory) is None:
            return
        (directory / "gallery.retired").unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        raise errors.StorageError(
            "Could not retire the gallery lease."
        ) from error


class InvalidKeyError(OSError):
    """The gallery key is damaged or is a link."""


def invalidate(library: file_folder.FileFolder) -> None:
    """Retires the gallery before a backup replaces the database."""
    try:
        if gallery_ownership.owner(library.directory) is None:
            return
        (library.directory / "gallery.key").unlink()
    except FileNotFoundError:
        return
    library.flush()


def _read_key(path: pathlib.Path) -> bytes:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise InvalidKeyError from error
        raise
    with os.fdopen(descriptor, "rb") as file:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise InvalidKeyError
        key = file.read(33)
    if len(key) != 32:
        raise InvalidKeyError
    return key


def lease_token(directory: pathlib.Path, *, create: bool = False) -> bytes:
    """Checks or starts a lease generation under the database guard.

    Returns:
        A token independent of the key authenticating stored records.

    Raises:
        FileNotFoundError: The lease generation has been retired.
        InvalidKeyError: The lease token is damaged or is a link.
    """
    path = directory / "gallery.retired"
    try:
        return _read_key(path)
    except FileNotFoundError, InvalidKeyError:
        if not create:
            raise
        path.unlink(missing_ok=True)
        token = os.urandom(32)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        with os.fdopen(os.open(path, flags, 0o600), "wb") as file:
            file.write(token)
        return token


def generation(directory: pathlib.Path, *, create: bool = False) -> bytes:
    """Reads the private generation key outside the detachable store.

    Returns:
        The key that authenticates records until the next restore.

    Raises:
        FileNotFoundError: The gallery is not initialized.
        InvalidKeyError: The key is damaged or is a link.
    """
    if gallery_ownership.owner(directory) is None:
        raise FileNotFoundError
    path = directory / "gallery.key"
    try:
        key = _read_key(path)
    except FileNotFoundError, InvalidKeyError:
        if not create:
            raise
        (directory / "gallery.retired").unlink(missing_ok=True)
        key = os.urandom(32)
        file_folder.write_whole(path, key)
        file_folder.FileFolder(directory).flush()
    return hmac.digest(key, _RECIPE.encode(), "sha256")
