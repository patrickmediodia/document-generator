"""Saves a copy of the library, while people use the app.

Files are copied while anyone can change the library. Only the last few, and
the database, are copied while nobody can.
"""

from collections.abc import Iterator
import contextlib
import datetime
import pathlib
import typing

from app import errors
from app.backup import folder
from app.backup import leftovers
from app.library import file_folder
from app.library import folder_lock
from app.library import library_use
from app.library.database import operations
from app.library.database import values
from app.library.database.sqlite import adapter as sqlite_adapter
from app.library.database.sqlite import connection as sqlite_connection
from app.library.database.sqlite import inspection

_AT_MOST_WHILE_HELD = 4


class Saved(typing.NamedTuple):
    """What a save did.

    Attributes:
        name: The new copy's name.
        templates: How many templates it has.
        new_files: How many files the backup folder did not have.
    """

    name: str
    templates: int
    new_files: int


@contextlib.contextmanager
def _disk_of(owner: str, directory: pathlib.Path) -> Iterator[None]:
    """Says whose disk is full, if writing to it fails for lack of room.

    Raises:
        BackupError: The disk is full.
        StorageError: Something else cannot be read or written.
        OSError: A folder cannot be used.
    """
    try:
        yield
    except (OSError, errors.StorageError) as error:
        if not errors.lacks_room(error):
            raise
        raise errors.BackupError(
            f"No copy was made, because the disk of {owner}, {directory}, is"
            " full. Make room on it, then save again."
        ) from error


class _Copier:
    """Copies files that the backup folder does not have yet.

    Attributes:
        new_files: How many were written.
    """

    def __init__(
        self, library: file_folder.FileFolder, backup: folder.BackupFolder
    ) -> None:
        self._library = library
        self._backup = backup.files
        self._backup_disk = backup.directory
        self._present: set[str] = set()
        self._unreadable: set[str] = set()
        # One fingerprint for each folder that holds a file of the copy.
        self._folders: dict[str, str] = {}
        self.new_files = 0

    def waiting(self, files: list[values.StoredFile]) -> int:
        """Counts the files that a copy may still write.

        Returns:
            How many were not yet seen to be there or to be unreadable.
        """
        seen = self._present | self._unreadable
        return sum(file.sha256 not in seen for file in files)

    def copy(self, files: list[values.StoredFile]) -> list[str]:
        """Copies what is missing.

        Returns:
            The fingerprints that are still missing, because the library's file
            cannot be read, or is gone or damaged.
        """
        missing = []
        for sha256, size in files:
            if sha256 in self._present:
                continue
            if not self._backup.has(sha256, size):
                content = self._library.read(sha256, size)
                if content is None:
                    self._unreadable.add(sha256)
                    missing.append(sha256)
                    continue
                with _disk_of("the backup folder", self._backup_disk):
                    self._backup.write(sha256, content)
                self.new_files += 1
            # Also for a file that was there: an interrupted save may not have
            # flushed its folder.
            self._folders[sha256[:2]] = sha256
            self._present.add(sha256)
        return missing

    def flush(self) -> None:
        """Puts on the disk that the files are there."""
        with _disk_of("the backup folder", self._backup_disk):
            for sha256 in self._folders.values():
                self._backup.flush_folder(sha256)


def _require_library(database: operations.Database) -> None:
    with database.look() as library:
        if library.is_blank:
            raise errors.BackupError("There is no library to save yet.")


def _restorable(local: pathlib.Path) -> inspection.Listing:
    """Checks a copy of the database as `restore` will.

    Returns:
        What it holds.

    Raises:
        BackupError: It could not be restored.
    """
    try:
        return inspection.read(local)
    except errors.BackupError as error:
        raise errors.BackupError(
            f"No copy was made, because it could not be restored: {error}."
            ' See "When save makes no copy" in'
            " docs/deployment/containers.md."
        ) from error


def _copy_database(
    database: operations.Database,
    path: pathlib.Path,
    copier: _Copier,
    local: pathlib.Path,
) -> None:
    """Copies all files, then the database, on the library's own disk.

    A file that is added can only be listed by the database after it is written,
    and none is removed while the library is held. So the copy of the database
    lists no file that was not copied.

    Raises:
        BackupError: A file of the library is damaged.
    """
    while True:
        copier.copy(database.used_files())
        with database.held() as held:
            files = held.used_files()
            if copier.waiting(files) > _AT_MOST_WHILE_HELD:
                continue
            damaged = copier.copy(files)
            if damaged:
                names = ", ".join(damaged)
                raise errors.BackupError(
                    "No copy was made, because these files of the library are"
                    f" damaged: {names}. Upload each again to"
                    " repair it, or delete its template, then save again."
                )
            # SQLite copies on a connection of its own, while this one holds
            # the library.
            sqlite_connection.copy_database(path, local)
            return


def _save(
    data_directory: pathlib.Path,
    backup_directory: pathlib.Path | None,
    time: datetime.datetime,
) -> Saved:
    """Does what `save` says.

    Returns:
        What was done.

    Raises:
        BackupError: There is nothing or nowhere to save, or a file is damaged.
    """
    backup = folder.open_apart(backup_directory, data_directory)
    library = file_folder.FileFolder(data_directory)
    database = sqlite_adapter.database(data_directory)
    another = "Another save into this folder is running. Wait until it ends."
    with (
        # What no narrower block names is written to the library's disk.
        _disk_of("the library", data_directory),
        library_use.shared(data_directory),
        folder_lock.held(backup.directory, exclusive=True, refusal=another),
    ):
        _require_library(database)
        library.create()
        with _disk_of("the backup folder", backup.directory):
            backup.create()
        copier = _Copier(library, backup)
        with leftovers.one_save(library.directory):
            # The database waits on the library's own disk, so that nobody has
            # to wait for the backup disk.
            local = library.directory / leftovers.SAVE_COPY
            local.unlink(missing_ok=True)
            try:
                local.touch(mode=0o600)
                _copy_database(
                    database,
                    library.directory / sqlite_adapter.FILE_NAME,
                    copier,
                    local,
                )
                templates = _restorable(local).templates
                copier.flush()
                with _disk_of("the backup folder", backup.directory):
                    name = backup.add(local, time)
            finally:
                local.unlink(missing_ok=True)
    return Saved(name, templates, copier.new_files)


def save(
    data_directory: pathlib.Path,
    backup_directory: pathlib.Path | None,
    time: datetime.datetime,
) -> Saved:
    """Adds a copy of the library to the backup folder.

    Args:
        data_directory: The library.
        backup_directory: Where the copies are.
        time: Names the copy.

    Returns:
        What was done.

    Raises:
        BackupError: There is nothing or nowhere to save, or a file is damaged.
        LockedError: A restore, or another save, is running.
        StartError: The library cannot be used.
        StorageError: Something cannot be read or written.
        OSError: A folder cannot be used.
    """
    try:
        return _save(data_directory, backup_directory, time)
    except errors.UnreadableDatabaseError as error:
        raise errors.BackupError(
            "No copy was made, because the library's database is damaged:"
            f' {error}. See "When save makes no copy" in'
            " docs/deployment/containers.md."
        ) from error
