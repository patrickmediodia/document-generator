"""Defines the operation that fills a template."""

import uuid

import fastapi

from app import api_models
from app.routers import error_responses
from app.web import dependencies
from app.web import request_guard
from app.word import media_types

_DOCX = media_types.FILES[0]


router = fastapi.APIRouter(
    prefix="/api/templates", route_class=request_guard.GuardedRoute
)


@router.post(
    "/{template_id}/documents",
    description="Fills a template and returns the Word document. Stores "
    "nothing.",
    # A class without a media type leaves the errors described as JSON.
    response_class=fastapi.Response,
    responses={
        200: {
            "description": "The finished document.",
            "content": {
                _DOCX: {"schema": {"type": "string", "format": "binary"}}
            },
        },
        403: error_responses.error(
            "The request came from another website or host."
        ),
        404: error_responses.error(
            "No template has this ID, or it is in the recycle bin."
        ),
        413: error_responses.error("The answers are too large."),
        422: error_responses.error("The request or an answer was rejected."),
        500: error_responses.error(
            "The file of the template is missing or damaged."
        ),
        503: error_responses.error(
            "The template store is unavailable, too many documents are being "
            "made, or documents cannot be filled just now."
        ),
    },
)
async def create_document(
    template_id: uuid.UUID,
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
) -> fastapi.Response:
    """Fills a template with the answers.

    Returns:
        The document, which no cache may keep.
    """
    made = await maker.make(template_id, document.answers, request)
    return fastapi.Response(
        made, media_type=_DOCX, headers={"cache-control": "no-store"}
    )
