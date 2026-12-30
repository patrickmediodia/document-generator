"""Defines the operation that fills a template."""

from typing import Annotated

import fastapi

from app import api_models
from app.routers import error_responses
from app.routers import output_responses
from app.web import delivery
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
    description=(
        "Fills a Word template without persisting the answers or document."
    ),
    # A class without a media type leaves the errors described as JSON.
    response_class=fastapi.Response,
    responses={
        200: output_responses.success(_DOCX),
        **error_responses.PROTECTED,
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
            + output_responses.CAPACITY
        ),
    },
)
async def create_document(
    output: Annotated[delivery.Delivery, fastapi.Depends(delivery.reserve)],
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
) -> fastapi.Response:
    """Fills a template with the answers.

    Returns:
        The local file or the status of the signed-in request.
    """
    made = await maker.make(output.template_id, document.answers, request)
    return output.respond(made, _DOCX)
