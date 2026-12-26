"""Knows where a backup folder keeps its copies and their files.

files/b8/b832002d…              each file once, shared by all copies
copies/20261225-090000.sqlite3  the database, once for each save
"""

import datetime
import pathlib
import re

from app import errors
from app.library import file_folder

_NAME = re.compile(r"[0-9]{8}-[0-9]{6}")
_SUFFIX = ".sqlite3"


class BackupFolder:
    """A backup folder that exists.

    Attributes:
        directory: The folder.
        files: Its files, laid out as in the library.
    """

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the folder is."""
        self.directory = directory.absolute()
        self.files = file_folder.FileFolder(self.directory)
        self._copies = self.directory / "copies"

    def create(self) -> None:
        """Creates the folders that are missing, private to this user.

        Raises:
            OSError: A folder cannot be created.
        """
        self.files.create()
        self._copies.mkdir(mode=0o700, exist_ok=True)

    def names(self) -> list[str]:
        """Lists the copies.

        Returns:
            Their names, which are their times, the oldest first.
        """
        stems = (p.stem for p in self._copies.glob(f"*{_SUFFIX}"))
        return sorted(name for name in stems if _NAME.fullmatch(name))

    def database(self, name: str) -> pathlib.Path:
        """Finds the database of one copy.

        Returns:
            Its path.

        Raises:
            BackupError: There is no copy of this name.
        """
        names = self.names()
        if not names:
            raise errors.BackupError("The backup folder has no copy yet.")
        if name not in names:
            found = ", ".join(names[-10:]) or "none"
            raise errors.BackupError(
                f"There is no copy '{name}'. The newest copies: {found}."
            )
        return self._copies / f"{name}{_SUFFIX}"

    def add(self, database: pathlib.Path, time: datetime.datetime) -> str:
        """Adds a database as a new copy. Its files must be saved already.

        Args:
            database: The database to copy.
            time: When it was saved.

        Returns:
            The copy's name: the time, or the first second after it that no
            copy has.

        Raises:
            StorageError: The copy cannot be written.
        """
        taken = set(self.names())
        while (name := time.strftime("%Y%m%d-%H%M%S")) in taken:
            time += datetime.timedelta(seconds=1)
        file_folder.put_copy(database, self._copies / f"{name}{_SUFFIX}")
        return name


def open_apart(
    directory: pathlib.Path | None, data_directory: pathlib.Path
) -> BackupFolder:
    """Takes a folder for copies, which must not be part of the library.

    Args:
        directory: The folder that was named, if any.
        data_directory: The library's folder.

    Returns:
        The folder.

    Raises:
        BackupError: None was named, it is not there, or it shares files with
            the library.
    """
    # It is never created: a missing one may be a disk that is not connected.
    if directory is None or not directory.is_dir():
        raise errors.BackupError(
            "Set DOCGEN_BACKUP_DIR to an existing folder for the copies, on"
            " another disk."
        )
    chosen, library = directory.resolve(), data_directory.resolve()
    if chosen.is_relative_to(library) or library.is_relative_to(chosen):
        raise errors.BackupError(
            "The backup folder and the library's folder must be apart. Set"
            " DOCGEN_BACKUP_DIR to a folder on another disk."
        )
    return BackupFolder(directory)
