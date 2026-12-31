"""Keeps every template and its file together, by the order of its steps.

A crash or power cut cannot leave a template without its file, as long as the
disk keeps what it confirms:

- A template is saved only after its file is on the disk, and is removed before
  the file is, which `file_cleanup` does.
- A row for the file is saved before the file is written, and removed only with
  the file. So every file on the disk is known, and nothing else is deleted.
  Only an interrupted restore leaves files without a row, and a marker.
- The database refuses to remove that row while anything uses the file, and
  lets nobody else change what uses it meanwhile.
- No file is removed while the database is damaged.
"""

from collections.abc import Callable
import logging
import uuid

from app import api_models
from app import errors
from app.library import file_cleanup
from app.library import file_folder
from app.library import template_names
from app.library.database import operations
from app.library.database import values

_LOGGER = logging.getLogger("uvicorn.error")
# A database needs some room even to delete, so uploads leave this much free.
_RESERVE_BYTES = 1024**3
_LIBRARY_FULL = (
    "The library is full. Open the recycle bin and delete templates for good,"
    " then try again. If it is empty, first delete templates that nobody needs."
)


class TemplateStore:
    """Adds and reads templates with their files."""

    def __init__(
        self,
        database: operations.Database,
        files: file_folder.FileFolder,
        limit_bytes: int,
    ) -> None:
        """Sets where templates are kept.

        Args:
            database: Keeps the details, and the list of files.
            files: Keeps the files.
            limit_bytes: The most that the files may take together.
        """
        self.database = database
        self.on_commit: Callable[[], None] = lambda: None
        self.cleanup = file_cleanup.FileCleanup(database, files)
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
            if not (errors.lacks_room(error) and self._can_list()):
                message = errors.unopened_message(self._files.directory, error)
                raise errors.StartError(message) from error
            is_full = True
        else:
            is_full = self._is_almost_full()
        if is_full:
            _LOGGER.error(
                "The disk is full, or almost full. Templates can be listed and"
                " filled. Make room to add or delete them."
            )
        self.cleanup.run_at_start()

    def _is_almost_full(self) -> bool:
        try:
            return self._files.free_bytes() < _RESERVE_BYTES
        except errors.StorageError:
            # An upload asks again, and then says so.
            return False

    def _can_list(self) -> bool:
        try:
            self.database.summaries()
        except errors.StorageError:
            return False
        return True

    def _open(self) -> None:
        # The files first: another copy that is starting a new library saves
        # its database before it writes a file.
        had_files = self._files.has_files()
        with self.database.look() as library:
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
        self.database.prepare()

    def add(
        self,
        template: api_models.Template,
        content: bytes,
        account: values.Account | None = None,
    ) -> api_models.Template | api_models.StoredTemplate:
        """Stores a template and its file, unless the file has a template.

        A name that another template has gets a number. A missing or damaged
        file is written again. A file that the library has already counts once,
        so it needs no room under the limit.

        Args:
            template: The template as the API describes it.
            content: The uploaded file.
            account: The verified account, if sign-in is on.

        Returns:
            The template that has the file: the given one as it was added, or
            the one that had the file before, which may be in the recycle bin.

        Raises:
            RefusedError: The library has no room for the file.
            DiskFullError: The disk is full or almost full.
            StorageError: The template or its file cannot be saved.
        """
        try:
            kept = self._add(template, content, account)

            if kept.id == template.id:
                self.on_commit()
            return kept
        except errors.StorageError as error:
            self.cleanup.remove(template.sha256)
            if errors.lacks_room(error):
                raise errors.DiskFullError(str(error)) from error
            raise

    def _add(
        self,
        template: api_models.Template,
        content: bytes,
        account: values.Account | None = None,
    ) -> api_models.Template | api_models.StoredTemplate:
        sha256 = template.sha256
        while True:
            # First save that the file may exist.
            self._announce(sha256, len(content))
            with self.database.change(sha256) as change:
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
                holder = change.template_with_file(account)
                if holder is not None:
                    return holder
                name = template_names.free(template.name, change.has_name)
                named = template.model_copy(update={"name": name})
                change.add(named, account)
                return named

    def _announce(self, sha256: str, size: int) -> None:
        """Saves that a file may exist, if the library has room for it.

        Raises:
            RefusedError: The library is full.
        """
        if self._announce_within_limit(sha256, size):
            return
        # What an interrupted upload or deletion left behind counts too.
        self.cleanup.remove_all()
        if not self._announce_within_limit(sha256, size):
            raise errors.RefusedError(
                api_models.ErrorCode.LIBRARY_FULL, _LIBRARY_FULL
            )

    def _announce_within_limit(self, sha256: str, size: int) -> bool:
        # One change, so that two uploads cannot both take the last room.
        with self.database.change(sha256) as change:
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

    def content(self, identifier: uuid.UUID) -> bytes | values.Binned | None:
        """Reads the file of one template, and compares it.

        Returns:
            The file, that the template is in the recycle bin, or None if there
            is no template with this ID.

        Raises:
            DamagedFileError: The file is missing or damaged.
            StorageError: The database cannot be read.
        """
        file = self.database.file_of(identifier)
        if not isinstance(file, values.StoredFile):
            return file
        content = self._files.read(file.sha256, file.size)
        if content is not None:
            return content
        # It may have been deleted while it was read.
        now = self.database.file_of(identifier)
        if not isinstance(now, values.StoredFile):
            return now
        raise errors.DamagedFileError(
            f"the file {file.sha256} is missing or damaged"
        )

    def summaries(
        self, account: values.Account | None = None
    ) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read. No file is read.

        Returns:
            Every readable template's summary, newest first.
        """
        return self.database.summaries(account)

    def get(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> api_models.Template | values.Binned | None:
        """Reads one template.

        Returns:
            The template, that it is in the recycle bin, or None if there is
            none with this ID.
        """
        return self.database.get(identifier, account)
