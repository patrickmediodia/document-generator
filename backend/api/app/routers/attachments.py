"""Declares native browser attachment retrieval."""

import fastapi

from app.routers import error_responses
from app.web import attachment
from app.word import media_types

router = fastapi.APIRouter()


@router.get(
    "/api/downloads/{request_id:path}",
    response_class=fastapi.Response,
    description=(
        "Navigate a same-origin iframe on the configured public "
        "host with exactly one valid __Host-session cookie. No "
        "X-Document-Account header is needed. Immediately before"
        " sending bytes the server atomically checks that the "
        "original POST session is still live for the original "
        "account and claims the file once. The ID, an account "
        "tag or a different session for the same account cannot "
        "authorize release. A foreign request leaves the "
        "original operation and session untouched. Never log the"
        " ID or file URL. Once claimed, sign-out, back-channel "
        "logout and expiry do not stop the transfer. The app "
        "sends one file for at most 5 minutes. Data already "
        "handed to the connection may still arrive after that."
        " No redirects, range resumes, HEAD claims or retries."
        " Errors carry no file or Content-Disposition header."
    ),
    openapi_extra={
        "parameters": [
            {
                "name": "request_id",
                "in": "path",
                "required": True,
                "schema": {
                    "type": "string",
                    "format": "uuid",
                    "title": "Request Id",
                },
            },
            {
                "name": "Sec-Fetch-Site",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "const": "same-origin"},
            },
            {
                "name": "Sec-Fetch-Mode",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "const": "navigate"},
            },
            {
                "name": "Sec-Fetch-Dest",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "const": "iframe"},
            },
            {
                "name": "Origin",
                "in": "header",
                "required": False,
                "description": (
                    "Must match the configured public origin when present."
                ),
                "schema": {"type": "string"},
            },
        ]
    },
    responses={
        200: {
            "description": (
                "The claimed file in the format requested by the POST. "
                "Sending the whole file may take 5 minutes in total, and one "
                "blocked piece 60 seconds. Past either limit the response "
                "stays incomplete and the download place is freed."
            ),
            "headers": {
                "Cache-Control": {
                    "required": True,
                    "schema": {"type": "string", "const": "no-store"},
                },
                "X-Content-Type-Options": {
                    "required": True,
                    "schema": {"type": "string", "const": "nosniff"},
                },
                "Content-Length": {
                    "required": True,
                    "schema": {"type": "integer", "minimum": 1},
                },
                "Content-Disposition": {
                    "required": True,
                    "description": (
                        "Use attachment with a safe template filename, "
                        "the matching .docx or .pdf extension and UTF-8 "
                        "filename*. Never use answers."
                    ),
                    "schema": {"type": "string"},
                },
            },
            "content": {
                media_type: {"schema": {"type": "string", "format": "binary"}}
                for media_type in (media_types.FILES[0], "application/pdf")
            },
        },
        401: error_responses.error(
            "login_required when there is no single live session cookie."
        ),
        403: error_responses.error(
            "request_not_allowed for a refused host, origin or navigation."
        ),
        404: error_responses.error(
            "If sign-in is off or the ID is invalid, unknown, "
            "foreign, expired or used, return attachment_unavailable"
            ' with the message "This download is unavailable."'
        ),
    },
)
async def get_attachment(request: fastapi.Request) -> fastapi.Response:
    """Returns a file only to the browser session that generated it."""
    return attachment.release(request)
