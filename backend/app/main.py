"""Defines the Documents Generator HTTP API."""

import asyncio
from collections.abc import AsyncGenerator, Callable
import contextlib
import datetime
import logging
import os
import pathlib
from typing import Annotated
import unicodedata
import uuid

import fastapi
from fastapi import concurrency
from fastapi import exceptions
from fastapi import responses
from starlette import requests

from app import access
from app import api_models
from app import errors
from app import storage
from app.word import fields
from app.word import packages

_LOGGER = logging.getLogger("uvicorn.error")
_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."
_MEDIA_TYPES = (f"{_WORD}document", f"{_WORD}template")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# How much of an oversized upload is read, and thrown away, before answering.
MAX_DISCARDED_BYTES = 1024 * 1024 * 1024
# Any other refusal is 422.
_STATUSES = {
    api_models.ErrorCode.REQUEST_NOT_ALLOWED: 403,
    api_models.ErrorCode.TEMPLATE_NOT_FOUND: 404,
    api_models.ErrorCode.FILE_TOO_LARGE: 413,
    api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE: 415,
    api_models.ErrorCode.STORAGE_UNAVAILABLE: 503,
}
_EXTENSIONS = ("docx", "dotx", "docm", "dotm", "doc", "dot")


def data_directory() -> pathlib.Path:
    """Reads where to keep templates from the environment.

    Returns:
        DOCGEN_DATA_DIR, or backend/data when it is unset or empty.
    """
    default = pathlib.Path(__file__).resolve().parents[1] / "data"
    return pathlib.Path(os.environ.get("DOCGEN_DATA_DIR") or default)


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


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _add_error_handlers(application: fastapi.FastAPI) -> None:
    """Gives every refusal the published error body."""

    def respond(
        code: api_models.ErrorCode, message: str
    ) -> responses.JSONResponse:
        body = api_models.ErrorResponse(code=code, message=message)
        return responses.JSONResponse(
            body.model_dump(mode="json"), _STATUSES.get(code, 422)
        )

    @application.exception_handler(errors.RefusedError)
    async def refused(
        unused_request: fastapi.Request, error: errors.RefusedError
    ) -> responses.JSONResponse:
        """Answers a refused request.

        Returns:
            The response.
        """
        return respond(error.code, error.message)

    @application.exception_handler(requests.ClientDisconnect)
    async def interrupted(
        unused_request: fastapi.Request, unused_error: requests.ClientDisconnect
    ) -> responses.Response:
        """Ends an upload whose client has gone.

        Returns:
            An empty response.
        """
        # Nobody is left to read this, and it is not an error of the server.
        return responses.Response(status_code=400)

    @application.exception_handler(storage.StorageError)
    async def unavailable(
        unused_request: fastapi.Request, error: storage.StorageError
    ) -> responses.JSONResponse:
        """Answers a request the store could not serve.

        Returns:
            The response.
        """
        # The message describes the database, never what it holds.
        _LOGGER.warning("The template store is unavailable: %s", error)
        return respond(
            api_models.ErrorCode.STORAGE_UNAVAILABLE,
            "Templates cannot be read or saved just now. Check the data "
            "directory and free disk space, then try again.",
        )

    @application.exception_handler(exceptions.RequestValidationError)
    async def invalid(
        unused_request: fastapi.Request,
        error: exceptions.RequestValidationError,
    ) -> responses.JSONResponse:
        """Answers a request with invalid parameters.

        Returns:
            The response.
        """
        advice = "Use a template ID from the list of templates."
        if any("filename" in detail["loc"] for detail in error.errors()):
            advice = (
                "Send the file's name, up to 255 characters, in the filename "
                "parameter."
            )
        return respond(
            api_models.ErrorCode.INVALID_REQUEST,
            f"The request is not valid. {advice}",
        )


async def _read_body(request: fastapi.Request) -> bytes:
    """Reads an upload, keeping no more of it than the limit.

    The server drops the connection if it answers while a client is still
    sending, and the client then sees a network error instead of the refusal.
    So the rest of an oversized body is read and thrown away first.

    Returns:
        The body.

    Raises:
        errors.RefusedError: The body is too large.
    """
    too_large = errors.RefusedError(
        api_models.ErrorCode.FILE_TOO_LARGE,
        "The file is over 10 MB. Make it smaller, for example by compressing "
        "its pictures, then upload it again.",
    )
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > MAX_DISCARDED_BYTES:
        raise too_large
    size = 0
    body = bytearray()
    async for chunk in request.stream():
        size += len(chunk)
        if size <= MAX_UPLOAD_BYTES:
            body += chunk
            continue
        body.clear()
        if size > MAX_DISCARDED_BYTES:
            raise too_large
    if size > MAX_UPLOAD_BYTES:
        raise too_large
    return bytes(body)


def _require_word_type(request: fastapi.Request) -> None:
    """Checks the upload's content type.

    Raises:
        errors.RefusedError: It is not a Word document type.
    """
    media = request.headers.get("content-type", "").partition(";")[0]
    if media.strip().lower() not in _MEDIA_TYPES:
        raise errors.RefusedError(
            api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            "Send a .docx or .dotx file with its Word content type.",
        )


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


def _templates_router(
    store: storage.TemplateStore, clock: Callable[[], datetime.datetime]
) -> fastapi.APIRouter:
    """Builds the template operations.

    Returns:
        The router.
    """
    router = fastapi.APIRouter(
        prefix="/api/templates",
        dependencies=[fastapi.Depends(access.require_local_source)],
        responses={
            403: _error("The request came from another website or host."),
            503: _error("The template store is unavailable."),
        },
    )
    # Checking a document can need much memory, so one is checked at a time.
    checking = asyncio.Lock()

    def save(name: str, content: bytes) -> api_models.Template:
        scan = fields.scan(packages.open_package(content))
        template = api_models.Template(
            id=uuid.uuid4(),
            name=_template_name(name),
            uploaded_at=clock(),
            fields=scan.fields,
            notices=scan.notices,
        )
        store.add(template, content)
        return template

    @router.get("")
    def list_templates() -> api_models.TemplateList:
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
    ) -> api_models.Template:
        """Reads the upload, then checks and stores it off the event loop.

        Returns:
            The new template.
        """
        _require_word_type(request)
        content = await _read_body(request)
        async with checking:
            return await concurrency.run_in_threadpool(save, filename, content)

    @router.get("/{template_id}", responses={404: _NOT_FOUND, 422: _INVALID})
    def get_template(template_id: uuid.UUID) -> api_models.Template:
        """Returns one template with its fields."""
        return _require_found(store.get(template_id))

    @router.delete(
        "/{template_id}",
        status_code=204,
        responses={404: _NOT_FOUND, 422: _INVALID},
    )
    def delete_template(template_id: uuid.UUID) -> None:
        """Deletes one template permanently."""
        _require_found(store.delete(template_id))

    return router


def create_app(
    directory: pathlib.Path,
    clock: Callable[[], datetime.datetime] = _utc_now,
) -> fastapi.FastAPI:
    """Builds the application.

    Args:
        directory: Where templates are kept. It is used from startup on.
        clock: Gives the upload time of a new template.

    Returns:
        The application.
    """
    store = storage.TemplateStore(directory)

    @contextlib.asynccontextmanager
    async def lifespan(_: fastapi.FastAPI) -> AsyncGenerator[None]:
        store.prepare()
        yield

    application = fastapi.FastAPI(
        title="Documents Generator API", lifespan=lifespan
    )

    @application.get("/api/health")
    async def health() -> api_models.HealthResponse:
        """Returns the API health status."""
        return api_models.HealthResponse(status="ok")

    _add_error_handlers(application)
    application.include_router(_templates_router(store, clock))
    return application


# Uvicorn loads app.main:app.
app = create_app(data_directory())
