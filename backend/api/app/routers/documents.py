"""Defines the operation that fills a template."""

import uuid

import fastapi

from app import api_models
from app.processing.pdf import making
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
    openapi_extra=error_responses.ACCOUNT,
    description="""\
Fills the template once. The required format selects Word (word)
or PDF (pdf). Only PDF uses a converter. Stores nothing.
Ignore Accept even if it excludes the requested type. Never
substitute another format or a prepared preview.
Local requests need no sign-in. On a configured installation require
the live session and matching account header before reading answers.""",
    # A class without a media type leaves the errors described as JSON.
    response_class=fastapi.Response,
    responses={
        200: {
            "description": (
                "word returns a Word document (.docx) with Content-Type\n"
                f"{_DOCX}.\n"
                "pdf returns a PDF (.pdf) with Content-Type application/pdf."
            ),
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in (_DOCX, "application/pdf")
            },
        },
        **error_responses.PROTECTED,
        404: error_responses.error(
            "No template has this ID, or it is in the recycle bin."
        ),
        413: error_responses.error("The answers are too large."),
        422: error_responses.error(
            "invalid_request for a missing or invalid format. The request "
            "or an answer can also be rejected. Only PDF can return "
            "conversion_failed."
        ),
        500: error_responses.error(
            "The file of the template is missing or damaged."
        ),
        503: error_responses.error(
            "The template store is unavailable, too many documents are being "
            "made, documents cannot be filled just now, or, for PDF only, "
            "no converter is connected (converter_unavailable)."
        ),
    },
)
async def create_document(
    template_id: uuid.UUID,
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
    converters: dependencies.ConvertersDep,
) -> fastapi.Response:
    """Fills a template with the answers.

    Returns:
        The document, which no cache may keep.
    """
    if document.format is api_models.DocumentFormat.PDF:
        pdf = await making.make(
            template_id, document.answers, request, maker, converters
        )
        return fastapi.Response(pdf, media_type="application/pdf")
    made = await maker.make(template_id, document.answers, request)
    return fastapi.Response(made, media_type=_DOCX)
