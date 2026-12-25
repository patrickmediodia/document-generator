"""Defines the operation that fills a template."""

import uuid

import fastapi

from app import api_models
from app import request_guard
from app.word import media_types

_DOCX = media_types.FILES[0]


def _error(description: str) -> dict[str, object]:
    return {"model": api_models.ErrorResponse, "description": description}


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
        403: _error("The request came from another website or host."),
        404: _error("No template has this ID."),
        413: _error("The answers are too large."),
        422: _error("The request or an answer was rejected."),
        503: _error("The template store is unavailable."),
    },
)
def create_document(
    template_id: uuid.UUID, request: api_models.DocumentRequest
) -> fastapi.Response:
    """Fills a template with the answers.

    Raises:
        NotImplementedError: Always, because no code fills a document.
    """
    del template_id, request
    raise NotImplementedError("No code fills a document.")
