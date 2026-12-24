"""Adds documents to the template library and finds what is in it."""

from collections.abc import Callable
import datetime
import unicodedata
import uuid

from fastapi import concurrency

from app import api_models
from app import checking
from app import errors
from app import storage
from app.word import check

_EXTENSIONS = ("docx", "dotx", "docm", "dotm", "doc", "dot")


def _template_name(filename: str) -> str:
    """Turns a file name into a template name.

    Returns:
        The name without folders, control characters or Word extension.
    """
    base = filename.replace("\\", "/").rpartition("/")[2]
    base = "".join(c for c in base if unicodedata.category(c) != "Cc").strip()
    stem, dot, extension = base.rpartition(".")
    if dot and extension.lower() in _EXTENSIONS:
        base = stem.strip()
    return base or "Untitled template"


def _store(
    store: storage.TemplateStore,
    clock: Callable[[], datetime.datetime],
    filename: str,
    content: bytes,
    scan: check.Accepted,
) -> api_models.Template:
    """Stores a document that was accepted.

    Returns:
        The new template.
    """
    template = api_models.Template(
        id=uuid.uuid4(),
        name=_template_name(filename),
        uploaded_at=clock(),
        fields=scan.fields,
        notices=scan.notices,
    )
    store.add(template, content)
    return template


async def create(
    checker: checking.Checker,
    store: storage.TemplateStore,
    clock: Callable[[], datetime.datetime],
    filename: str,
    content: bytes,
) -> api_models.Template:
    """Checks a document and, if it is accepted, stores it.

    Args:
        checker: Checks the document.
        store: Where templates are kept.
        clock: Gives the upload time.
        filename: The uploaded file's name.
        content: The file.

    Returns:
        The new template.
    """
    scan = await checker.check(content)
    return await concurrency.run_in_threadpool(
        _store, store, clock, filename, content, scan
    )


def require_found[Found](found: Found | None) -> Found:
    """Checks the result of looking up a template.

    Returns:
        What was found.

    Raises:
        errors.RefusedError: There is no such template.
    """
    if not found:
        raise errors.RefusedError(
            api_models.ErrorCode.TEMPLATE_NOT_FOUND,
            "No template has this ID. Refresh the list of templates.",
        )
    return found
