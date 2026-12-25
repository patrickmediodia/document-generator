"""Defines the errors that one part of the app raises for another."""

import pathlib

from app import api_models


class StorageError(Exception):
    """Templates cannot be read or saved."""


class DiskFullError(StorageError):
    """Nothing can be saved, because there is no room left."""


class UnreadableDatabaseError(StorageError):
    """The file of the library is not a database that SQLite can read."""


class DamagedFileError(StorageError):
    """The file of a template is missing or damaged."""


class StartError(StorageError):
    """The library cannot be opened. The message says why and what to do."""


def unopened_message(directory: pathlib.Path, cause: Exception) -> str:
    """Says that a library could not be opened, and what to look at.

    Returns:
        The message of the `StartError`.
    """
    return (
        f"Cannot open the library in {directory}: {cause}. Check that the app"
        " can read and write it and that its disk has room, or restore a saved"
        " copy."
    )


class LockedError(Exception):
    """Another process uses a folder in a way that excludes this one."""


class BackupError(Exception):
    """A copy cannot be saved or restored. The message says what to do."""


class RefusedError(Exception):
    """Carries a published error code and advice for the client."""

    def __init__(
        self,
        code: api_models.ErrorCode,
        message: str,
        *,
        close: bool = False,
    ) -> None:
        """Stores the refusal.

        Args:
            code: The published error code.
            message: What went wrong and what to do next.
            close: Whether to give up on what the client is still sending.
        """
        super().__init__(message)
        self.code = code
        self.message = message
        self.close = close
