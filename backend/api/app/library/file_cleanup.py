"""Removes the files that no template uses, each with its record.

A damaged database can say of a good file that nothing uses it. So before
anything is removed the database is checked, and if it is damaged every file
stays.
"""

from collections.abc import Callable
import logging

from app import errors
from app.library import file_folder
from app.library import restore_marker
from app.library.database import operations

_LOGGER = logging.getLogger("uvicorn.error")


def _log_kept(kept: str, error: Exception) -> None:
    if isinstance(error, errors.UnreadableDatabaseError):
        _LOGGER.error(
            "%s kept, and nothing is cleaned up, because the library's database"
            ' is damaged: %s. See "A damaged database" in'
            " docs/deployment/containers.md.",
            kept,
            error,
        )
        return
    if isinstance(error, errors.UnreadableMarkerError):
        _LOGGER.error(
            "%s kept, because %s. It only takes room. To clear it up, save the"
            " library, then restore that new copy.",
            kept,
            error,
        )
        return
    _LOGGER.warning("%s kept for now: %s", kept, error)


class FileCleanup:
    """Clears up the files of one library. Never fails: it tries again later."""

    def __init__(
        self, database: operations.Database, files: file_folder.FileFolder
    ) -> None:
        """Sets what is cleaned.

        Args:
            database: Keeps the list of files.
            files: Keeps the files.
        """
        self._database = database
        self._files = files

    def run_at_start(self) -> None:
        """Removes what has no record too, before anybody uses the library.

        A stopped repair leaves a part of a file, and a stopped restore leaves
        whole files.
        """
        try:
            self._remove_unrecorded()
        except (OSError, errors.StorageError) as error:
            _log_kept("What a stopped repair or restore left is", error)
            if isinstance(error, errors.UnreadableDatabaseError):
                return
        self.remove_all()

    def _remove_unrecorded(self) -> None:
        # Nobody writes a file while the library is held.
        with self._database.held() as held:
            marker = restore_marker.read(self._files)
            found = self._files.found()
            if marker is None and not found.parts:
                return
            held.require_sound()
            for sha256 in found.parts:
                self._files.remove_part(sha256)
            if marker is None:
                return
            # Any record keeps its file. Which copy this is shows only in the
            # files that something uses, as a copy names no others.
            unnamed = found.files - held.named_files()
            if {file.sha256 for file in held.used_files()} in marker.copies:
                self._finish_restore(unnamed)
                return
            self._finish_restore(unnamed & marker.added)
            if kept := len(unnamed - marker.added):
                _LOGGER.warning(
                    "After an unfinished restore, %d files that no record names"
                    " are kept, because the backup folder may not have them.",
                    kept,
                )

    def _finish_restore(self, files: set[str]) -> None:
        # First, or a power cut could bring the replaced database back, without
        # its files.
        self._files.flush()
        for sha256 in files:
            self._files.remove(sha256)
        self._files.flush_folders(files)
        # Last, so that the next start goes on with what failed.
        restore_marker.remove(self._files)

    def remove_all(self, stopping: Callable[[], bool] = lambda: False) -> None:
        """Removes what a deletion, a crash or a failure left behind.

        Args:
            stopping: True once the rest has to wait for another time.
        """
        try:
            unused = self._database.unused_files()
        except errors.StorageError as error:
            _log_kept("Unused files are", error)
            return
        for sha256 in unused:
            if stopping():
                return
            self._remove(sha256, is_sound=True)

    def remove(self, sha256: str) -> None:
        """Removes a file and its row, if nothing uses them.

        A failure is only logged.
        """
        self._remove(sha256, is_sound=False)

    def _remove(self, sha256: str, *, is_sound: bool) -> None:
        """Does what `remove` says.

        Args:
            sha256: The fingerprint of the file.
            is_sound: True if the database was checked just before.
        """
        try:
            with self._database.change(sha256) as change:
                if not is_sound:
                    change.require_sound()
                # The database refuses while anything uses the file.
                if change.forget_file():
                    self._files.remove(sha256)
                    self._files.flush_folder(sha256)
        except errors.StorageError as error:
            _log_kept(f"The unused file {sha256} is", error)
