"""The shared library of templates."""

from collections.abc import Callable
import datetime
import hashlib
import typing
import unicodedata
import uuid

from fastapi import concurrency

from app import api_models
from app import checking
from app import errors
from app import template_store
from app.word import date_starts
from app.word import results


def _template_name(filename: str) -> str:
    """Turns a file name into a template name.

    Returns:
        The name without folders, control characters or Word extension.
    """
    base = filename.replace("\\", "/").rpartition("/")[2]
    base = "".join(c for c in base if unicodedata.category(c) != "Cc").strip()
    stem, dot, extension = base.rpartition(".")
    word = ("docx", "dotx", "docm", "dotm", "doc", "dot")
    if dot and extension.lower() in word:
        base = stem.strip()
    return base or "Untitled template"


_NOT_FOUND = (
    api_models.ErrorCode.TEMPLATE_NOT_FOUND,
    "No template has this ID. Refresh the list of templates.",
)


class Uploaded(typing.NamedTuple):
    """How an upload of an accepted file ended.

    Attributes:
        template: The new template, or the one that already holds the file.
        was_stored: True if the file was already in the library.
    """

    template: api_models.Template
    was_stored: bool


class TemplateLibrary:
    """Adds, lists, reads and deletes templates."""

    def __init__(
        self,
        store: template_store.TemplateStore,
        programs: checking.DocumentPrograms,
        clock: Callable[[], datetime.datetime],
    ) -> None:
        """Sets what the library is made of.

        Args:
            store: Where templates are kept.
            programs: Check a document before it is added.
            clock: Gives the upload time.
        """
        self._store = store
        self._programs = programs
        self._clock = clock

    def _keep(
        self, filename: str, content: bytes, scan: results.Accepted
    ) -> Uploaded:
        scan = date_starts.settle(scan)
        template = api_models.Template(
            id=uuid.uuid4(),
            name=_template_name(filename),
            uploaded_at=self._clock(),
            sha256=hashlib.sha256(content).hexdigest(),
            fields=scan.fields,
            notices=scan.notices,
        )
        stored = self._store.add(template, content)
        return Uploaded(stored or template, was_stored=stored is not None)

    async def add(self, filename: str, content: bytes) -> Uploaded:
        """Checks a document and, if it is accepted and new, stores it.

        Args:
            filename: The uploaded file's name.
            content: The file.

        Returns:
            The template that holds the file, and whether it was there before.

        Raises:
            errors.RefusedError: The document cannot be used or checked.
        """
        scan = await self._programs.check(content)
        return await concurrency.run_in_threadpool(
            self._keep, filename, content, scan
        )

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read.

        Returns:
            Every readable template's summary, newest first.
        """
        return self._store.summaries()

    def get(self, identifier: uuid.UUID) -> api_models.Template:
        """Reads one template.

        Returns:
            The template.

        Raises:
            errors.RefusedError: There is no such template.
        """
        template = self._store.get(identifier)
        if template is None:
            raise errors.RefusedError(*_NOT_FOUND)
        return template

    def content(self, identifier: uuid.UUID) -> bytes:
        """Reads the file of one template.

        Returns:
            The file as it was uploaded.

        Raises:
            errors.RefusedError: There is no such template.
        """
        content = self._store.content(identifier)
        if content is None:
            raise errors.RefusedError(*_NOT_FOUND)
        return content

    def delete(self, identifier: uuid.UUID) -> None:
        """Deletes one template.

        Raises:
            errors.RefusedError: There is no such template.
        """
        if not self._store.delete(identifier):
            raise errors.RefusedError(*_NOT_FOUND)
