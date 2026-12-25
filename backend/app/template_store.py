"""Keeps every template and its file together, by the order of its steps.

A crash or power cut cannot leave a template without its file, as long as the
disk keeps what it confirms:

- A template is saved only after its file is on the disk, and is removed before
  the file is.
- A row for the file is saved before the file is written, and removed only with
  the file. So every file on the disk is known, and nothing else is deleted.
- The database refuses to remove that row while anything uses the file, and
  lets nobody else change what uses it meanwhile.
"""

import errno
import itertools
import logging
import uuid

from app import api_models
from app import errors
from app import file_folder
from app import template_names
from app.database import sqlite

_LOGGER = logging.getLogger("uvicorn.error")
_NO_ROOM = (errno.ENOSPC, errno.EDQUOT)
# SQLite needs a little room even to delete, so uploads leave this much free.
_RESERVE_BYTES = 1024**3
_LIBRARY_FULL = (
    "The library is full. Delete templates that nobody needs, then try again."
)


def _lacks_room(error: Exception) -> bool:
    """Tells a full disk from other failures.

    Returns:
        True if only room is missing.
    """
    if isinstance(error, errors.DiskFullError):
        return True
    cause = error if isinstance(error, OSError) else error.__cause__
    return isinstance(cause, OSError) and cause.errno in _NO_ROOM


def _with_free_name(
    change: sqlite.Change, template: api_models.Template
) -> api_models.Template:
    """Numbers the template's name if a template in the gallery has it.

    Returns:
        The template, with a name that none has.
    """
    if not change.has_name(template.name):
        return template
    numbered = (
        template_names.numbered(template.name, number)
        for number in itertools.count(2)
    )
    name = next(name for name in numbered if not change.has_name(name))
    return template.model_copy(update={"name": name})


class TemplateStore:
    """Adds, reads and deletes templates with their files."""

    def __init__(
        self,
        database: sqlite.Database,
        files: file_folder.FileFolder,
        limit_bytes: int,
    ) -> None:
        """Sets where templates are kept.

        Args:
            database: Keeps the details, and the list of files.
            files: Keeps the files.
            limit_bytes: The most that the files may take together.
        """
        self._database = database
        self._files = files
        self._limit_bytes = limit_bytes

    def prepare(self) -> None:
        """Opens the library, creating what a new one needs, and cleans up.

        A library that can be read is opened also when its disk is full.

        Raises:
            StartError: The library cannot be opened. A refused start changes no
                template or file.
        """
        try:
            self._open()
        except errors.StartError:
            raise
        except (OSError, errors.StorageError) as error:
            if not (_lacks_room(error) and self._can_list()):
                message = errors.unopened_message(self._files.directory, error)
                raise errors.StartError(message) from error
            _LOGGER.error(
                "The disk is full. Templates can be listed and filled. Make"
                " room to add or delete them."
            )
        self._clean_up_everything()

    def _can_list(self) -> bool:
        try:
            self._database.summaries()
        except errors.StorageError:
            return False
        return True

    def _open(self) -> None:
        # The files first: another copy that is starting a new library saves
        # its database before it writes a file.
        had_files = self._files.has_files()
        with self._database.look() as library:
            if library.is_blank and had_files:
                raise errors.StartError(
                    f"The files of the library in {self._files.directory} are"
                    " there, but templates.sqlite3 is missing or empty. Nothing"
                    " was changed. Put it back or restore a saved copy."
                )
            # Look again: another copy may have added the first template. It
            # cannot delete it while the database is being looked at.
            if library.has_template and not (
                had_files or self._files.has_files()
            ):
                raise errors.StartError(
                    "The database of the library in"
                    f' {self._files.directory} is there, but the "files" folder'
                    " is missing or empty. Nothing was changed. If the files"
                    " are on another disk, connect it. Otherwise restore a"
                    " saved copy."
                )
        self._files.create()
        self._database.prepare()

    def _clean_up_everything(self) -> None:
        """Removes what a crash or a failure left behind. Never fails."""
        try:
            unused = self._database.unused_files()
        except errors.StorageError as error:
            _LOGGER.warning("Unused files are kept for now: %s", error)
            return
        for sha256 in unused:
            self._clean_up(sha256)

    def _clean_up(self, sha256: str) -> None:
        """Removes a file and its row, if nothing uses them.

        A failure is only logged, and the next start tries again.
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

    def add(
        self, template: api_models.Template, content: bytes
    ) -> api_models.Template:
        """Stores a template and its file, unless the file has a template.

        A name that another template has gets a number. A missing or damaged
        file is written again. A file that the library has already counts once,
        so it needs no room under the limit.

        Args:
            template: The template as the API describes it.
            content: The uploaded file.

        Returns:
            The template that has the file: the given one as it was added, or
            the one that had the file before.

        Raises:
            RefusedError: The library has no room for the file.
            DiskFullError: The disk is full or almost full.
            StorageError: The template or its file cannot be saved.
        """
        try:
            return self._add(template, content)
        except errors.StorageError as error:
            self._clean_up(template.sha256)
            if _lacks_room(error):
                raise errors.DiskFullError(str(error)) from error
            raise

    def _add(
        self, template: api_models.Template, content: bytes
    ) -> api_models.Template:
        sha256 = template.sha256
        while True:
            # First save that the file may exist.
            self._announce(sha256, len(content))
            with self._database.change(sha256) as change:
                # Somebody deleted the file in between, so start again.
                if not change.is_announced():
                    continue
                # Then put the file on the disk.
                if self._files.read(sha256, len(content)) is None:
                    self._require_reserve()
                    self._files.write(sha256, content)
                # Also for a good file: flushing it may have failed before.
                self._files.flush_folder(sha256)
                # Only now save the template.
                holder = change.template_with_file()
                if holder is not None:
                    return holder
                named = _with_free_name(change, template)
                change.add(named)
                return named

    def _announce(self, sha256: str, size: int) -> None:
        """Saves that a file may exist, if the library has room for it.

        Raises:
            RefusedError: The library is full.
        """
        if self._announce_within_limit(sha256, size):
            return
        # What an interrupted upload or deletion left behind counts too.
        self._clean_up_everything()
        if not self._announce_within_limit(sha256, size):
            raise errors.RefusedError(
                api_models.ErrorCode.LIBRARY_FULL, _LIBRARY_FULL
            )

    def _announce_within_limit(self, sha256: str, size: int) -> bool:
        # One change, so that two uploads cannot both take the last room.
        with self._database.change(sha256) as change:
            # A file with a record is counted already.
            fits = change.is_announced() or (
                change.total_size() + size <= self._limit_bytes
            )
            if fits:
                change.announce(size)
            return fits

    def _require_reserve(self) -> None:
        free = self._files.free_bytes()
        if free < _RESERVE_BYTES:
            raise errors.DiskFullError(f"only {free} bytes are free")

    def delete(self, identifier: uuid.UUID) -> bool:
        """Deletes one template, and its file if nothing else uses it.

        Returns:
            True if there was one with this ID.

        Raises:
            StorageError: The template cannot be removed.
        """
        file = self._database.file_of(identifier)
        if file is None:
            return False
        # First remove the template, and save.
        with self._database.change(file.sha256) as change:
            if not change.remove(identifier):
                return False
        # Only then the file. Not after a failure above: a power cut could
        # still bring the template back.
        self._clean_up(file.sha256)
        return True

    def content(self, identifier: uuid.UUID) -> bytes | None:
        """Reads the file of one template, and compares it.

        Returns:
            The file, or None if there is no template with this ID.

        Raises:
            DamagedFileError: The file is missing or damaged.
            StorageError: The database cannot be read.
        """
        file = self._database.file_of(identifier)
        if file is None:
            return None
        content = self._files.read(file.sha256, file.size)
        if content is not None:
            return content
        # It may have been deleted while it was read.
        if self._database.file_of(identifier) is None:
            return None
        raise errors.DamagedFileError(
            f"the file {file.sha256} is missing or damaged"
        )

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read. No file is read.

        Returns:
            Every readable template's summary, newest first.
        """
        return self._database.summaries()

    def get(self, identifier: uuid.UUID) -> api_models.Template | None:
        """Reads one template.

        Returns:
            The template, or None if there is none with this ID.
        """
        return self._database.get(identifier)
