"""Defines the operation that gives a filled template as a PDF."""

from typing import Annotated

import fastapi

from app import api_models
from app.processing.pdf import making
from app.routers import error_responses
from app.routers import output_responses
from app.web import delivery
from app.web import dependencies
from app.web import request_guard

_PDF = "application/pdf"


router = fastapi.APIRouter(
    prefix="/api/templates", route_class=request_guard.GuardedRoute
)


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
