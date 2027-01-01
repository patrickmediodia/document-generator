"""Puts a copy in the place of the library, while the app is stopped.

The order of the steps keeps the old library or the restored one whole,
whichever step fails, so that running it again finishes it:

1. Write the new database beside the old one and flush it. A full disk most
   likely shows here, with nothing changed.
2. Check that private copy, which is the very file that is renamed later.
3. Leave a marker, then add the files that the library lacks. None is changed or
   removed.
4. Settle the old database. Its crash journal stays until SQLite has applied
   it, as it may be the only way back to a whole library.
5. Rename the new database into place.
6. Only then remove the files that it does not list, and last the marker.

If it stops between 3 and 6, some files have no record in the database that is
there. The next start finds the marker, which says which of them may go.
"""

import pathlib
import typing

from app import errors
from app.backup import check
from app.backup import folder
from app.library import file_folder
from app.library import gallery_generation
from app.library import library_use
from app.library import restore_marker
from app.library.database import values
from app.library.database.sqlite import adapter as sqlite_adapter
from app.library.database.sqlite import inspection


class Restored(typing.NamedTuple):
    """What a restore did.

    Attributes:
        name: The copy that is the library now.
        templates: How many templates it has.
        replaced: How many the library had before, or None if it could not be
            read.
        uncleared: Why some files of the old library are still there, or "".
    """

    name: str
    templates: int
    replaced: int | None
    uncleared: str


def _put_files(
    files: list[values.StoredFile],
    source: file_folder.FileFolder,
    library: file_folder.FileFolder,
) -> None:
    """Writes each file that the library does not have whole.

    Raises:
        BackupError: A file of the copy cannot be read.
    """
    for sha256, size in files:
        if library.read(sha256, size) is None:
            content = source.read(sha256, size)
            if content is None:
                raise errors.BackupError(
                    f"The file {sha256} of the copy cannot be read."
                )
            library.write(sha256, content)
    # Also for a good file: flushing it may have failed before.
    library.flush_folders(file.sha256 for file in files)


def _settle(database: pathlib.Path) -> int | None:
    """Settles the old database, and says the way on if that is not possible.

    Returns:
        How many templates it has, or None if that cannot be read.

    Raises:
        BackupError: A journal cannot be applied. The library is as it was.
    """
    try:
        return inspection.settle(database)
    except errors.JournalError as error:
        raise errors.BackupError(
            f"The library was not changed. {error.journal} beside its database"
            f" holds a change that cannot be applied: {error}. If a disk is"
            " full, make room and restore again. Otherwise see"
            ' "When restore cannot apply a journal" in'
            " docs/deployment/containers.md."
        ) from error


def _swap(new: pathlib.Path, database: pathlib.Path) -> None:
    """Puts the new database in the old one's place.

    Raises:
        BackupError: It is in place, but may not stay through a power cut.
        StorageError: It cannot be renamed. The library is as it was.
    """
    try:
        file_folder.put_in_place(new, database)
    except errors.UnflushedError as error:
        raise errors.BackupError(
            "The restored library is in place, but it may not stay through a"
            f" power cut: {error}. Run the same restore again."
        ) from error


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
        BackupError: The copy cannot be restored, and the library is as it was.
            Or it is in place, as the message says, but not flushed.
        LockedError: The library is in use.
        StorageError: Something cannot be read or written.
        OSError: A folder cannot be used.
    """
    backup = folder.open_apart(backup_directory, data_directory)
    library = file_folder.FileFolder(data_directory)
    database = library.directory / sqlite_adapter.FILE_NAME
    with library_use.alone(data_directory):
        source = backup.database(name)
        library.create()
        with file_folder.staged_copy(source, database) as new:
            checked = check.of_database(new, backup.files, name)
            if checked.damaged:
                names = ", ".join(checked.damaged)
                raise errors.BackupError(
                    f"{name} cannot be restored, because these files are"
                    f" missing or damaged: {names}. The library was not"
                    " changed."
                )
            named = {file.sha256 for file in checked.files}
            restore_marker.write(
                library,
                named,
                {f.sha256 for f in checked.files if not library.has(*f)},
            )
            _put_files(checked.files, backup.files, library)
            replaced = _settle(database)
            gallery_generation.invalidate(library)
            _swap(new, database)
        uncleared = ""
        try:
            # Only now, and only here, is the folder searched.
            library.remove_others(named)
            restore_marker.remove(library)
        except (OSError, errors.StorageError) as error:
            uncleared = str(error)
    return Restored(name, checked.templates, replaced, uncleared)
