"""Puts a copy in the place of the library, while the app is stopped.

Until the database is swapped, the old library stays whole: files are only
added to it. So an interrupted restore is finished by running it again.
"""

import pathlib
import typing

from app import errors
from app import file_folder
from app import library_use
from app.backup import check
from app.backup import folder
from app.database import sqlite
from app.database import sqlite_copy


class Restored(typing.NamedTuple):
    """What a restore did.

    Attributes:
        name: The copy that is the library now.
        templates: How many templates it has.
        replaced: How many the library had before, or None if it could not be
            read.
    """

    name: str
    templates: int
    replaced: int | None


def _put_files(
    files: list[sqlite.StoredFile],
    source: file_folder.FileFolder,
    library: file_folder.FileFolder,
) -> None:
    """Writes each file that the library does not have whole.

    Raises:
        BackupError: A file of the copy cannot be read.
    """
    folders: dict[str, str] = {}
    for sha256, size in files:
        if library.read(sha256, size) is None:
            content = source.read(sha256, size)
            if content is None:
                raise errors.BackupError(
                    f"The file {sha256} of the copy cannot be read."
                )
            library.write(sha256, content)
        # Also for a good file: flushing it may have failed before.
        folders[sha256[:2]] = sha256
    for sha256 in folders.values():
        library.flush_folder(sha256)


def restore(
    data_directory: pathlib.Path,
    backup_directory: pathlib.Path | None,
    name: str,
) -> Restored:
    """Replaces the library with a copy, once the whole copy was checked.

    Args:
        data_directory: The library.
        backup_directory: Where the copies are.
        name: The copy.

    Returns:
        What was done.

    Raises:
        BackupError: The copy cannot be restored. The library is as it was.
        LockedError: The library is in use.
        StorageError: Something cannot be read or written.
        OSError: A folder cannot be used.
    """
    backup = folder.open_apart(backup_directory, data_directory)
    library = file_folder.FileFolder(data_directory)
    database = library.directory / sqlite.FILE_NAME
    with library_use.alone(data_directory):
        checked = check.copy(backup, name)
        if checked.damaged:
            names = ", ".join(checked.damaged)
            raise errors.BackupError(
                f"{name} cannot be restored, because these files are missing or"
                f" damaged: {names}. The library was not"
                " changed."
            )
        library.create()
        _put_files(checked.files, backup.files, library)
        replaced = sqlite_copy.settle(database)
        file_folder.put_copy(backup.database(name), database)
        # Only now, and only here, is the folder searched.
        library.remove_others({file.sha256 for file in checked.files})
    return Restored(name, checked.templates, replaced)
