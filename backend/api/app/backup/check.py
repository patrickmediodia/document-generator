"""Compares every file that a database lists with its fingerprint."""

import pathlib
import typing

from app import errors
from app.backup import folder
from app.library import file_folder
from app.library import library_use
from app.library.database import values
from app.library.database.sqlite import adapter as sqlite_adapter
from app.library.database.sqlite import inspection


class Checked(typing.NamedTuple):
    """What a check found.

    Attributes:
        name: The copy, or "library".
        templates: How many templates it has.
        files: The files that they use.
        damaged: The fingerprints of missing or damaged files.
    """

    name: str
    templates: int
    files: list[values.StoredFile]
    damaged: list[str]


def _damaged(
    files: list[values.StoredFile], stored: file_folder.FileFolder
) -> list[values.StoredFile]:
    return [file for file in files if stored.read(*file) is None]


def copy(backup: folder.BackupFolder, name: str | None) -> Checked:
    """Says whether a copy can be restored.

    Args:
        backup: The backup folder.
        name: The copy, or None for the newest one.

    Returns:
        What was found.

    Raises:
        BackupError: There is no such copy, or its database cannot be used.
    """
    name = name or next(reversed(backup.names()), "")
    return of_database(backup.database(name), backup.files, name)


def of_database(
    path: pathlib.Path, files: file_folder.FileFolder, name: str
) -> Checked:
    """Says whether one database of a copy, and its files, can be restored.

    Args:
        path: The database.
        files: The files of the backup folder.
        name: The copy.

    Returns:
        What was found.

    Raises:
        BackupError: The database cannot be used.
    """
    try:
        listing = inspection.read(path)
    except errors.BackupError as error:
        raise errors.BackupError(f"{name}: {error}") from error
    damaged = [file.sha256 for file in _damaged(listing.files, files)]
    return Checked(name, listing.templates, listing.files, damaged)


def copy_named(
    backup_directory: pathlib.Path | None,
    data_directory: pathlib.Path,
    name: str | None,
) -> Checked:
    """Checks a copy in the folder that was named.

    Returns:
        What was found.

    Raises:
        BackupError: There is no such folder or copy, or it cannot be used.
    """
    return copy(folder.open_apart(backup_directory, data_directory), name)


def library(data_directory: pathlib.Path) -> Checked:
    """Checks the library itself, also while people use it.

    Returns:
        What was found.

    Raises:
        BackupError: There is no library, or its database cannot be used.
        LockedError: It is being restored.
    """
    database = data_directory.absolute() / sqlite_adapter.FILE_NAME
    with library_use.shared(data_directory):
        if not database.exists():
            raise errors.BackupError("There is no library yet.")
        try:
            listing = inspection.read(database, writable=True)
        except errors.StartError as error:
            raise errors.BackupError(str(error)) from error
        except errors.BackupError as error:
            raise errors.BackupError(f"The library: {error}") from error
        stored = file_folder.FileFolder(data_directory)
        damaged = _damaged(listing.files, stored)
        if damaged:
            # A file may have been deleted while it was read. Look again while
            # nobody can delete.
            with sqlite_adapter.database(data_directory).held() as held:
                used = set(held.used_files())
                damaged = _damaged([f for f in damaged if f in used], stored)
    names = [file.sha256 for file in damaged]
    return Checked("library", listing.templates, listing.files, names)
