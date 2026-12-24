"""Defines the template operations."""

from collections.abc import Callable
import datetime
from typing import Annotated
import unicodedata
import uuid

import fastapi
from fastapi import concurrency

from app import api_models
from app import dependencies
from app import errors
from app import storage
from app import upload_queue
from app.word import check

_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."
_MEDIA_TYPES = (f"{_WORD}document", f"{_WORD}template")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# How much of a refused upload is read, and thrown away, before answering.
MAX_DISCARDED_BYTES = 1024 * 1024 * 1024
_EXTENSIONS = ("docx", "dotx", "docm", "dotm", "doc", "dot")


def _error(description: str) -> dict[str, object]:
    return {"model": api_models.ErrorResponse, "description": description}


_NOT_FOUND = _error("No template has this ID.")
_INVALID = _error("The request is invalid.")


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


async def _read_body(request: fastapi.Request, keep: int) -> bytes | None:
    """Reads a body to its end, keeping it only if it is small enough.

    The server drops the connection if it answers while a client is still
    sending, and the client then sees a network error instead of the refusal.
    So the body of a refused upload is read and thrown away first.

    Args:
        request: The upload.
        keep: The largest size to return.

    Returns:
        The body, or None if it is larger than that.
    """
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > MAX_DISCARDED_BYTES:
        return None
    size = 0
    body = bytearray()
    async for chunk in request.stream():
        size += len(chunk)
        if size <= keep:
            body += chunk
            continue
        body.clear()
        if size > MAX_DISCARDED_BYTES:
            return None
    return bytes(body) if size <= keep else None


async def _read_upload(request: fastapi.Request) -> bytes:
    """Checks an upload's content type and size, then reads it.

    Returns:
        The file.

    Raises:
        errors.RefusedError: It is not a Word document type or is too large.
    """
    media = request.headers.get("content-type", "").partition(";")[0]
    if media.strip().lower() not in _MEDIA_TYPES:
        await _read_body(request, keep=0)
        raise errors.RefusedError(
            api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            "Send a .docx or .dotx file with its Word content type.",
        )
    content = await _read_body(request, keep=MAX_UPLOAD_BYTES)
    if content is None:
        raise errors.RefusedError(
            api_models.ErrorCode.FILE_TOO_LARGE,
            "The file is over 10 MB. Make it smaller, for example by "
            "compressing its pictures, then upload it again.",
        )
    return content


def _require_found[Found](found: Found | None) -> Found:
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


router = fastapi.APIRouter(
    prefix="/api/templates",
    dependencies=[fastapi.Depends(dependencies.require_local_source)],
    responses={
        403: _error("The request came from another website or host."),
        503: _error("The template store is unavailable."),
    },
)


def _create(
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


@router.get("")
def list_templates(store: dependencies.StoreDep) -> api_models.TemplateList:
    """Returns every template, newest first."""
    return api_models.TemplateList(templates=store.summaries())


@router.post(
    "",
    status_code=201,
    description="Checks, scans and stores a Word document.",
    responses={
        413: _error("The file is over 10 MB."),
        415: _error("The content type is not a Word document type."),
        422: _error("The request or document was rejected."),
        503: _error(
            "The template store is unavailable, or too many files are being "
            "checked."
        ),
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in _MEDIA_TYPES
            },
        }
    },
)
async def upload_template(
    request: fastapi.Request,
    filename: Annotated[str, fastapi.Query(min_length=1, max_length=255)],
    store: dependencies.StoreDep,
    clock: dependencies.ClockDep,
    uploads: dependencies.UploadQueueDep,
    checker: dependencies.CheckerDep,
) -> api_models.Template:
    """Receives the upload, then checks and stores it when its turn comes.

    Returns:
        The new template.
    """
    with uploads.place() as placed:
        async with upload_queue.body_limit():
            if not placed:
                await _read_body(request, keep=0)
                raise upload_queue.busy()
            content = await _read_upload(request)
        async with uploads.turn():
            scan = await checker.check(content)
            return await concurrency.run_in_threadpool(
                _create, store, clock, filename, content, scan
            )


@router.get("/{template_id}", responses={404: _NOT_FOUND, 422: _INVALID})
def get_template(
    template_id: uuid.UUID, store: dependencies.StoreDep
) -> api_models.Template:
    """Returns one template with its fields."""
    return _require_found(store.get(template_id))


@router.delete(
    "/{template_id}",
    status_code=204,
    responses={404: _NOT_FOUND, 422: _INVALID},
)
def delete_template(
    template_id: uuid.UUID, store: dependencies.StoreDep
) -> None:
    """Deletes one template permanently."""
    _require_found(store.delete(template_id))
