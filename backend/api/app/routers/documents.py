"""Defines the operation that fills a template."""

from typing import Annotated

import fastapi

from app import api_models
from app.processing.pdf import making
from app.routers import error_responses
from app.web import delivery
from app.web import dependencies
from app.web import request_guard
from app.word import media_types

_DOCX = media_types.FILES[0]
_PDF = "application/pdf"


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
            "description": "With sign-in off, the finished file. "
            rf"""word returns a Word document
(.docx) with Content-Type
{_DOCX}.
pdf returns a PDF (.pdf) with Content-Type application/pdf.

With sign-in on, either format returns an ASCII text/plain stream
and no file bytes. After generation the server immediately flushes
`ready <id>\n` with a fresh random lowercase UUIDv4 independent of
identity. Keep the POST open and navigate an iframe to
/api/downloads/{{request_id}} using that ID within 15 seconds of
readiness. The file claimed there has the requested format. The
final line is `released\n` on claim. It is `expired\n` if the 15
seconds pass or the session ends first and the client is still
connected. Each \n is one LF. Release confirms authorization
only. The browser can still block or cancel the save. Disconnect,
cancellation, logout, restart or failure ends any pending claim.
Never redirect, compress, buffer or cache this stream.""",
            "content": {
                **{
                    media: {"schema": {"type": "string", "format": "binary"}}
                    for media in (_DOCX, _PDF)
                },
                "text/plain": {"schema": {"type": "string"}},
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
            "conversion_failed. With sign-in on, a body that does not match "
            "the request schema (invalid_request), such as one with a "
            "missing or invalid format, takes no download place. It gets this "
            "answer even when no download place is free or no template has "
            "the ID."
        ),
        500: error_responses.error(
            "The file of the template is missing or damaged."
        ),
        503: error_responses.error(
            "The template store is unavailable, too many documents are being "
            "made, documents cannot be filled just now, or, for PDF only, "
            "no converter is connected (converter_unavailable). With sign-in "
            "on, server_busy also applies at either transfer limit, when this "
            "person, across all their sessions, or the installation already "
            "has its configured number of downloads in progress, by default 5 "
            "for a person and 20 for the installation. Both formats count, "
            "from admission through transfer. The message says which limit "
            "applies and nothing about other people."
        ),
    },
)
async def create_document(
    output: Annotated[delivery.Delivery, fastapi.Depends(delivery.reserve)],
    document: api_models.DocumentRequest,
    request: fastapi.Request,
    maker: dependencies.DocumentMakerDep,
    converters: dependencies.ConvertersDep,
) -> fastapi.Response:
    """Fills a template with the answers.

    Returns:
        The local file or the status of the signed-in request.
    """
    if document.format is api_models.DocumentFormat.PDF:
        media_type = _PDF
        made = await making.make(
            output.template_id, document.answers, request, maker, converters
        )
    else:
        media_type = _DOCX
        made = await maker.make(output.template_id, document.answers, request)
    return output.respond(made, media_type)
