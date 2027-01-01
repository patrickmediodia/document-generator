"""Turns errors into the contract's error body."""

import logging

import fastapi
from fastapi import exceptions
from fastapi import responses
from starlette import requests

from app import api_models
from app import errors

_LOGGER = logging.getLogger("uvicorn.error")
# Any other refusal is 422.
_STATUSES = {
    api_models.ErrorCode.PREVIEW_PENDING: 409,
    api_models.ErrorCode.PREVIEW_UNAVAILABLE: 409,
    api_models.ErrorCode.LOGIN_REQUIRED: 401,
    api_models.ErrorCode.REQUEST_NOT_ALLOWED: 403,
    api_models.ErrorCode.NOT_PERMITTED: 403,
    api_models.ErrorCode.TEMPLATE_NOT_FOUND: 404,
    api_models.ErrorCode.TEMPLATE_IN_RECYCLE_BIN: 404,
    api_models.ErrorCode.FILE_TOO_LARGE: 413,
    api_models.ErrorCode.ANSWERS_TOO_LARGE: 413,
    api_models.ErrorCode.UNSUPPORTED_MEDIA_TYPE: 415,
    api_models.ErrorCode.TEMPLATE_FILE_DAMAGED: 500,
    api_models.ErrorCode.STORAGE_UNAVAILABLE: 503,
    api_models.ErrorCode.LIBRARY_FULL: 503,
    api_models.ErrorCode.DISK_FULL: 503,
    api_models.ErrorCode.SERVER_BUSY: 503,
    api_models.ErrorCode.CONVERTER_UNAVAILABLE: 503,
}


def refusal(
    code: api_models.ErrorCode,
    message: str,
    status: int | None = None,
    *,
    same_name: api_models.TemplateName | None = None,
) -> responses.JSONResponse:
    """Returns a refusal with the published API error body."""
    body = api_models.ErrorResponse(
        code=code, message=message, same_name=same_name
    )
    return responses.JSONResponse(
        # A body names a template only where there is one to name.
        body.model_dump(mode="json", exclude_none=True),
        status or _STATUSES.get(code, 422),
    )


async def _refused(
    unused_request: fastapi.Request, error: errors.RefusedError
) -> responses.JSONResponse:
    return refusal(error.code, error.message, same_name=error.same_name)


async def _interrupted(
    unused_request: fastapi.Request, unused_error: requests.ClientDisconnect
) -> responses.Response:
    # Nobody is left to read this, and it is not an error of the server.
    return responses.Response(status_code=400)


async def _unavailable(
    unused_request: fastapi.Request, error: errors.StorageError
) -> responses.JSONResponse:
    # The message describes the database, never what it holds.
    _LOGGER.warning("The template store is unavailable: %s", error)
    return refusal(
        api_models.ErrorCode.STORAGE_UNAVAILABLE,
        "Templates cannot be read or saved just now. Check the data directory "
        "and free disk space, then try again.",
    )


async def _disk_full(
    unused_request: fastapi.Request, error: errors.DiskFullError
) -> responses.JSONResponse:
    # The message describes the disk, never what it holds.
    _LOGGER.warning("The disk is full or almost full: %s", error)
    return refusal(
        api_models.ErrorCode.DISK_FULL,
        "The disk of the app is almost full. Ask the person who runs the app "
        "to make room.",
    )


async def _damaged(
    unused_request: fastapi.Request, error: errors.DamagedFileError
) -> responses.JSONResponse:
    # The message names the file by its fingerprint.
    _LOGGER.warning("A template cannot be filled: %s", error)
    return refusal(
        api_models.ErrorCode.TEMPLATE_FILE_DAMAGED,
        "The file of this template is missing or damaged. Upload the same "
        "file again to repair it, or ask the person who runs the app to "
        "restore it.",
    )


async def _invalid(
    unused_request: fastapi.Request, error: exceptions.RequestValidationError
) -> responses.JSONResponse:
    locations = [detail["loc"] for detail in error.errors()]
    advice = "Use a template ID from the list of templates."
    # An answer may be named like a parameter, so the body comes first.
    if any(location[0] == "body" for location in locations):
        advice = (
            'Send "format" ("word" or "pdf") and "answers" as JSON. '
            "Use field IDs with text, true or false values."
        )
    elif any("filename" in location for location in locations):
        advice = (
            "Send the file's name, up to 255 characters, in the filename "
            "parameter."
        )
    return refusal(
        api_models.ErrorCode.INVALID_REQUEST,
        f"The request is not valid. {advice}",
    )


def register(application: fastapi.FastAPI) -> None:
    """Gives every refusal the published error body.

    Args:
        application: The application that gets the handlers.
    """
    application.exception_handler(errors.RefusedError)(_refused)
    application.exception_handler(requests.ClientDisconnect)(_interrupted)
    application.exception_handler(errors.StorageError)(_unavailable)
    application.exception_handler(errors.DiskFullError)(_disk_full)
    application.exception_handler(errors.DamagedFileError)(_damaged)
    application.exception_handler(exceptions.RequestValidationError)(_invalid)
