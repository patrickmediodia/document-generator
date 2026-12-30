"""Defines PDF downloads and blank previews."""

from typing import Annotated
import uuid

import fastapi

from app import api_models
from app.processing.pdf import making
from app.routers import error_responses
from app.routers import output_responses
from app.web import delivery
from app.web import dependencies
from app.web import preview
from app.web import request_guard

_PDF = "application/pdf"


router = fastapi.APIRouter(
    prefix="/api/templates", route_class=request_guard.GuardedRoute
)


_ERRORS = {
    **error_responses.PROTECTED,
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
        "connected." + output_responses.CAPACITY
    ),
}


@router.post(
    "/{template_id}/pdfs",
    openapi_extra=error_responses.ACCOUNT,
    description=(
        "Fills a template and converts it to PDF without "
        "persisting the answers or file."
    ),
    # A class without a media type leaves the errors described as JSON.
    response_class=fastapi.Response,
    responses={
        200: output_responses.success(_PDF),
        **_ERRORS,
    },
)
async def create_pdf(
    output: Annotated[delivery.Delivery, fastapi.Depends(delivery.reserve)],
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
    converters: dependencies.ConvertersDep,
) -> fastapi.Response:
    """Fills a template with the answers and converts the result.

    Returns:
        The local file or the status of the signed-in request.
    """
    pdf = await making.make(
        output.template_id, document.answers, request, maker, converters
    )
    return output.respond(pdf, _PDF)


@router.post(
    "/{template_id}/preview",
    openapi_extra=error_responses.ACCOUNT,
    description=(
        "Renders a blank PDF without field defaults, storage or an attachment."
    ),
    response_class=fastapi.Response,
    responses={
        200: {
            "description": "The blank template for in-memory viewing.",
            "headers": {
                "Cache-Control": {
                    "required": True,
                    "schema": {"type": "string", "const": "no-store"},
                },
                "X-Content-Type-Options": {
                    "required": True,
                    "schema": {"type": "string", "const": "nosniff"},
                },
            },
            "content": {
                _PDF: {"schema": {"type": "string", "format": "binary"}}
            },
        },
        **_ERRORS,
    },
)
async def preview_template(
    template: Annotated[uuid.UUID, fastapi.Depends(preview.reserve)],
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
    converters: dependencies.ConvertersDep,
) -> fastapi.Response:
    """Returns a PDF with every answer left blank."""
    pdf = await making.make(template, {}, request, maker, converters)
    return preview.Preview(pdf)
