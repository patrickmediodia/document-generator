"""Defines the operation that gives a filled template as a PDF."""

import uuid

import fastapi

from app import api_models
from app.processing.pdf import making
from app.routers import error_responses
from app.web import dependencies
from app.web import request_guard

_PDF = "application/pdf"


router = fastapi.APIRouter(
    prefix="/api/templates", route_class=request_guard.GuardedRoute
)


@router.post(
    "/{template_id}/pdfs",
    description="Fills a template and returns it as a PDF. Stores nothing.",
    # A class without a media type leaves the errors described as JSON.
    response_class=fastapi.Response,
    responses={
        200: {
            "description": "The finished document as a PDF.",
            "content": {
                _PDF: {"schema": {"type": "string", "format": "binary"}}
            },
        },
        403: error_responses.error(
            "The request came from another website or host."
        ),
        404: error_responses.error(
            "No template has this ID, or it is in the recycle bin."
        ),
        413: error_responses.error("The answers are too large."),
        422: error_responses.error(
            "The request or an answer was rejected, or the document cannot be "
            "made into a PDF."
        ),
        500: error_responses.error(
            "The file of the template is missing or damaged."
        ),
        503: error_responses.error(
            "The template store is unavailable, too many documents are being "
            "made, documents cannot be filled just now, or no converter is "
            "connected."
        ),
    },
)
async def create_pdf(
    template_id: uuid.UUID,
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
    converters: dependencies.ConvertersDep,
) -> fastapi.Response:
    """Fills a template with the answers and converts the result.

    Returns:
        The PDF, which no cache may keep.
    """
    pdf = await making.make(
        template_id, document.answers, request, maker, converters
    )
    return fastapi.Response(
        pdf, media_type=_PDF, headers={"cache-control": "no-store"}
    )
