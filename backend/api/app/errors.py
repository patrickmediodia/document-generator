"""Defines the errors that one part of the app raises for another."""

import errno
import pathlib

from app import api_models

_NO_ROOM = (errno.ENOSPC, errno.EDQUOT)


class StorageError(Exception):
    """Templates cannot be read or saved."""


class DiskFullError(StorageError):
    """Nothing can be saved, because there is no room left."""


class UnreadableDatabaseError(StorageError):
    """The library's database is damaged, or not one that SQLite can read."""


class JournalError(StorageError):
    """A journal beside the database holds a change that cannot be applied.

    Attributes:
        journal: The journal's file name.
    """

    def __init__(self, journal: str, cause: str) -> None:
        """Names the journal, and what keeps it from being applied."""
        super().__init__(cause)
        self.journal = journal


class UnreadableMarkerError(StorageError):
    """What an unfinished restore has left to do cannot be read."""


class UnflushedError(StorageError):
    """A file is in place, but may not stay through a power cut."""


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


def lacks_room(error: Exception) -> bool:
    """Tells a full disk from other failures.

    Returns:
        True if only room is missing.
    """
    if isinstance(error, DiskFullError):
        return True
    cause = error if isinstance(error, OSError) else error.__cause__
    return isinstance(cause, OSError) and cause.errno in _NO_ROOM


class LockedError(Exception):
    """Another process uses a folder in a way that excludes this one."""


class BackupError(Exception):
    """A copy cannot be saved or restored. The message says what to do."""


TEMPLATE_NOT_FOUND = (
    api_models.ErrorCode.TEMPLATE_NOT_FOUND,
    "No template has this ID. Refresh the list of templates.",
)


class RefusedError(Exception):
    """Carries a published error code and advice for the client."""

    def __init__(
        self,
        code: api_models.ErrorCode,
        message: str,
        *,
        close: bool = False,
        same_name: api_models.TemplateName | None = None,
    ) -> None:
        """Stores the refusal.

        Args:
            code: The published error code.
            message: What went wrong and what to do next.
            close: Whether to give up on what the client is still sending.
            same_name: The template in the gallery with the name of the one
                that is in the recycle bin.
        """
        super().__init__(message)
        self.code = code
        self.message = message
        self.close = close
        self.same_name = same_name
