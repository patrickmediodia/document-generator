"""Defines the template operations."""

from typing import Annotated
import uuid

import fastapi
from fastapi import responses

from app import api_models
from app.routers import error_responses
from app.web import dependencies
from app.web import local_source
from app.word import media_types

_NOT_FOUND = error_responses.error("No template has this ID.")
_UNUSABLE = "No template has this ID, or it is in the recycle bin."
_INVALID = error_responses.error("The request is invalid.")


router = fastapi.APIRouter(
    prefix="/api/templates",
    dependencies=[fastapi.Depends(local_source.require_local_source)],
    responses={
        **error_responses.PROTECTED,
        503: error_responses.error("The template store is unavailable."),
    },
)


@router.get("", openapi_extra=error_responses.ACCOUNT)
def list_templates(
    library: dependencies.LibraryDep,
) -> api_models.TemplateList:
    """Returns every template that can be read, newest first."""
    return api_models.TemplateList(templates=library.summaries())


@router.post(
    "",
    status_code=201,
    # A template in the recycle bin has more to say than a new one.
    response_model=api_models.Template,
    description="Checks, scans and stores a Word document.",
    responses={
        200: {
            "model": api_models.StoredTemplate,
            "description": (
                "The file is already stored, in the gallery or in the recycle"
                " bin"
            ),
        },
        413: error_responses.error("The file is over 10 MB."),
        415: error_responses.error(
            "The content type is not a Word document type."
        ),
        422: error_responses.error("The request or document was rejected."),
        503: error_responses.error(
            "The template store is unavailable, too many files are being "
            "checked, or the library or its disk is full."
        ),
    },
    openapi_extra={
        **error_responses.ACCOUNT,
        "requestBody": {
            "required": True,
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in media_types.FILES
            },
        },
    },
)
async def upload_template(
    request: fastapi.Request,
    response: fastapi.Response,
    filename: Annotated[str, fastapi.Query(min_length=1, max_length=255)],
    queue: dependencies.UploadQueueDep,
    library: dependencies.LibraryDep,
) -> api_models.Template | responses.JSONResponse:
    """Receives the upload, then checks and stores it when its turn comes.

    Returns:
        The new template, or with status 200 the one that already holds the
        file.
    """
    async with queue.admit(request) as content:
        uploaded = await library.add(filename, content)
    if isinstance(uploaded.template, api_models.StoredTemplate):
        return responses.JSONResponse(uploaded.template.model_dump(mode="json"))
    if uploaded.was_stored:
        response.status_code = 200
    return uploaded.template


@router.get(
    "/{template_id}",
    openapi_extra=error_responses.ACCOUNT,
    response_model=api_models.Template,
    description="Returns one template with its fields.",
    responses={404: error_responses.error(_UNUSABLE), 422: _INVALID},
)
def get_template(
    template_id: uuid.UUID, library: dependencies.LibraryDep
) -> responses.Response:
    """Returns one template with its fields.

    The JSON is written here, in the thread that read the template, so that the
    fields are freed at once. Many readers of thousands of list options would
    otherwise hold them all in memory while each waits to be answered.

    Returns:
        The template as JSON.
    """
    return responses.Response(
        library.get(template_id).model_dump_json(),
        media_type="application/json",
    )


@router.delete(
    "/{template_id}",
    openapi_extra=error_responses.ACCOUNT,
    status_code=204,
    description="Moves one template to the recycle bin, which removes it after "
    "30 days. A template that is there already stays as it is.",
    responses={
        403: error_responses.DELETE_FORBIDDEN,
        404: _NOT_FOUND,
        422: _INVALID,
    },
)
def delete_template(
    template_id: uuid.UUID,
    recycle_bin: dependencies.RecycleBinDep,
    account: dependencies.AccountDep,
) -> None:
    """Moves one template to the recycle bin."""
    recycle_bin.move(template_id, account)
