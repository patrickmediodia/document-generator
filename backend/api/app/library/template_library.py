"""The shared library of templates."""

from collections.abc import Callable
import datetime
import hashlib
import typing
import unicodedata
import uuid

from fastapi import concurrency

from app import api_models
from app import errors
from app.library import template_store
from app.library.database import values
from app.word import date_starts
from app.word import results
from app.word.fields import list_text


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


class DocumentChecker(typing.Protocol):
    """Checks a document before it is added."""

    async def check(self, content: bytes) -> results.Accepted:
        """Finds the fields of a document that can be used."""

    def remember(
        self, identifier: uuid.UUID, sha256: str, scan: results.Accepted
    ) -> None:
        """Keeps the inspection of a committed upload."""


def _require_usable[Found](found: Found | values.Binned | None) -> Found:
    """Refuses a template that cannot be opened or filled.

    Returns:
        What was found of a template in the gallery.

    Raises:
        errors.RefusedError: There is none, or it is in the recycle bin.
    """
    if found is None:
        raise errors.RefusedError(*errors.TEMPLATE_NOT_FOUND)
    if isinstance(found, values.Binned):
        raise errors.RefusedError(
            api_models.ErrorCode.TEMPLATE_IN_RECYCLE_BIN,
            "This template is in the recycle bin.",
            same_name=found.same_name,
        )
    return found


class Uploaded(typing.NamedTuple):
    """How an upload of an accepted file ended.

    Attributes:
        template: The new template, or the one that already holds the file,
            which may be in the recycle bin.
        was_stored: True if the file was already in the library.
    """

    template: api_models.Template | api_models.StoredTemplate
    was_stored: bool


class TemplateLibrary:
    """Adds, lists and reads templates."""

    def __init__(
        self,
        store: template_store.TemplateStore,
        programs: DocumentChecker,
        clock: Callable[[], datetime.datetime],
        account: values.Account | None = None,
    ) -> None:
        """Sets what the library is made of.

        Args:
            store: Where templates are kept.
            programs: Check a document before it is added.
            clock: Gives the upload time.
            account: Who opened this request, if sign-in is on.
        """
        self._store = store
        self._programs = programs
        self._clock = clock
        self._account = account

    def _keep(
        self, filename: str, content: bytes, scan: results.Accepted
    ) -> Uploaded:
        settled = date_starts.settle(scan)
        template = api_models.Template(
            may_delete=True,
            uploaded_by=self._account.name if self._account else None,
            id=uuid.uuid4(),
            name=_template_name(filename),
            uploaded_at=self._clock(),
            sha256=hashlib.sha256(content).hexdigest(),
            fields=settled.fields,
            notices=settled.notices,
        )
        kept = self._store.add(template, content, self._account)
        self._programs.remember(kept.id, template.sha256, scan)
        return Uploaded(kept, was_stored=kept.id != template.id)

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
        # Only here, so that a template stored before still fills.
        list_text.require_room(scan.fields)
        return await concurrency.run_in_threadpool(
            self._keep, filename, content, scan
        )

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read.

        Returns:
            Every readable template's summary, newest first.
        """
        return self._store.summaries(self._account)

    def get(self, identifier: uuid.UUID) -> api_models.Template:
        """Reads one template.

        Returns:
            The template.

        Raises:
            errors.RefusedError: There is no such template, or it is in the
                recycle bin.
        """
        return _require_usable(self._store.get(identifier, self._account))

    def content(self, identifier: uuid.UUID) -> bytes:
        """Reads the file of one template.

        Returns:
            The file as it was uploaded.

        Raises:
            errors.RefusedError: There is no such template, or it is in the
                recycle bin.
        """
        return _require_usable(self._store.content(identifier))
