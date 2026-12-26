"""Removes the files that no template uses, each with its record."""

from collections.abc import Callable
import logging

from app import errors
from app.library import file_folder
from app.library.database import sqlite

_LOGGER = logging.getLogger("uvicorn.error")


class FileCleanup:
    """Clears up the files of one library. Never fails: it tries again later."""

    def __init__(
        self, database: sqlite.Database, files: file_folder.FileFolder
    ) -> None:
        """Sets what is cleaned.

        Args:
            database: Keeps the list of files.
            files: Keeps the files.
        """
        self._database = database
        self._files = files

    def remove_all(self, stopping: Callable[[], bool] = lambda: False) -> None:
        """Removes what a deletion, a crash or a failure left behind.

        Args:
            stopping: True once the rest has to wait for another time.
        """
        try:
            unused = self._database.unused_files()
        except errors.StorageError as error:
            _LOGGER.warning("Unused files are kept for now: %s", error)
            return
        for sha256 in unused:
            if stopping():
                return
            self.remove(sha256)

    def remove(self, sha256: str) -> None:
        """Removes a file and its row, if nothing uses them.

        A failure is only logged.
        """
        try:
            with self._database.change(sha256) as change:
                # The database refuses while anything uses the file.
                if change.forget_file():
                    self._files.remove(sha256)
                    self._files.flush_folder(sha256)
        except errors.StorageError as error:
            _LOGGER.warning(
                "The unused file %s is kept for now: %s", sha256, error
            )
