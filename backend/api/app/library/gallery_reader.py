"""Pins verified gallery outputs and checks their eligibility for release."""

from collections.abc import Callable
import dataclasses
import hashlib
import hmac
import os
import pathlib
import uuid

from app import api_models
from app import errors
from app.library import gallery_files
from app.library import gallery_generation
from app.library import template_store
from app.library.database import gallery_queue


class Unavailable(errors.RefusedError):
    """A missing, damaged or stale preview."""

    def __init__(self) -> None:
        """Reports the same reason for any unusable preview."""
        super().__init__(
            api_models.ErrorCode.PREVIEW_UNAVAILABLE,
            "This preview is unavailable. Try again later.",
        )


@dataclasses.dataclass(frozen=True, repr=False)
class Preview:
    """A verified record, independent of later writes to the gallery."""

    version: gallery_queue.Version
    generation: bytes
    content: bytes
    output: gallery_files.Output

    def validator(self, context: str) -> str:
        """Returns an opaque strong validator for this local access context."""
        digest = hmac.new(
            self.output.key(self.generation), b"local preview\0", "sha256"
        )
        digest.update(context.encode())
        digest.update(b"\0")
        digest.update(str(self.version).encode())
        digest.update(self.content)
        return '"' + digest.hexdigest() + '"'


class Reader:
    """Reads only committed files under the installation's library guard."""

    def __init__(
        self,
        store: template_store.TemplateStore,
        directory: pathlib.Path,
        blocked: Callable[[gallery_files.Failure], bool],
    ) -> None:
        """Uses the store already held by the application."""
        self._store = store
        self._blocked = blocked
        self._directory = directory
        self.queued: tuple[gallery_queue.Version, ...] = ()

    def _active(self, identifier: uuid.UUID) -> gallery_queue.Version:
        with self._store.database.reading() as session:
            version = gallery_queue.current(session, identifier)
        if version is None:
            raise errors.RefusedError(
                api_models.ErrorCode.TEMPLATE_NOT_FOUND,
                "This template is unavailable.",
            )
        return version

    def require_current(self, preview: Preview) -> None:
        """Checks the recipe and active version before another release.

        Raises:
            errors.RefusedError: The template is no longer active.
            Unavailable: The version or recipe changed.
        """
        try:
            key = gallery_generation.generation(self._directory)
        except OSError as error:
            raise Unavailable() from error
        if (
            key != preview.generation
            or self._active(preview.version.identifier) != preview.version
        ):
            raise Unavailable()

    def intact(self, version: gallery_queue.Version) -> bool:
        """Returns whether the stored original matches the committed version."""
        try:
            content = self._store.content(version.identifier)
        except errors.DamagedFileError:
            return False
        return (
            isinstance(content, bytes)
            and hashlib.sha256(content).hexdigest() == version.sha256
        )

    def pin(self, identifier: uuid.UUID, *, picture: bool = False) -> Preview:
        """Verifies both the source and the prepared record.

        Returns:
            The pinned preview.

        Raises:
            errors.RefusedError: Inactive template or pending render.
            Unavailable: The stored record cannot be used.
        """
        version = self._active(identifier)
        try:
            if not self.intact(version):
                raise Unavailable()
            with self._store.database.writing() as session:
                if gallery_queue.current(session, identifier) != version:
                    raise Unavailable()
                with gallery_files.opened(self._directory) as folder:
                    output = (
                        gallery_files.Output.PNG
                        if picture
                        else gallery_files.Output.PDF
                    )
                    return self._read(folder, version, output)
        except OSError as error:
            raise Unavailable() from error

    def _read(
        self,
        folder: int,
        version: gallery_queue.Version,
        output: gallery_files.Output,
    ) -> Preview:
        generation = gallery_generation.generation(self._directory)
        result = gallery_files.read(folder, generation, version, output)
        if isinstance(result, bytes):
            return Preview(version, generation, result, output)
        if result and self._blocked(result):
            raise Unavailable()
        try:
            os.stat(
                f"{version.identifier}.lease",
                dir_fd=folder,
                follow_symlinks=False,
            )
        except FileNotFoundError as error:
            if version not in self.queued:
                raise Unavailable() from error
        if output is gallery_files.Output.PNG:
            pdf = gallery_files.read(
                folder,
                generation,
                version,
                gallery_files.Output.PDF,
                failure_only=True,
            )
            if isinstance(pdf, gallery_files.Failure) and self._blocked(pdf):
                raise Unavailable()
        raise errors.RefusedError(
            api_models.ErrorCode.PREVIEW_PENDING,
            "This preview is being prepared. Try again later.",
        )
