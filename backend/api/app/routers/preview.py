"""Declares the local stored blank PDF operation."""

import uuid

import fastapi

from app.library import gallery_reader
from app.routers import error_responses
from app.web import dependencies
from app.web import preview

router = fastapi.APIRouter(prefix="/api/templates")
_HEADERS = {
    "Cache-Control": {
        "required": True,
        "schema": {"type": "string", "const": "no-store"},
    },
    "X-Content-Type-Options": {
        "required": True,
        "schema": {"type": "string", "const": "nosniff"},
    },
    "Cross-Origin-Resource-Policy": {
        "required": True,
        "schema": {"type": "string", "const": "same-origin"},
    },
    "Accept-Ranges": {
        "required": True,
        "schema": {"type": "string", "const": "bytes"},
    },
    "ETag": {
        "required": True,
        "schema": {"type": "string", "pattern": '^"[a-zA-Z0-9_-]+"$'},
    },
    "Content-Length": {
        "required": True,
        "schema": {"type": "integer", "minimum": 1, "maximum": 26214400},
    },
}
_CONTENT = {
    "application/pdf": {"schema": {"type": "string", "format": "binary"}}
}


@router.get(
    "/{template_id}/preview",
    description="""\
Returns the stored blank PDF without content coding. It has at most 25 MiB.
Supply no answers, query or body. This read never starts conversion.
Available only on a local installation with sign-in off. Check the local
Host and browser source first. With sign-in configured, enforce normal
access checks and refuse even a valid session before disclosing file
information. This includes display checks and range requests.
Before each release, verify local access, the active template version
and its current rendering recipe. Stop sending
if these checks fail. All responses carry Cache-Control: no-store,
X-Content-Type-Options: nosniff and Cross-Origin-Resource-Policy: same-origin.
Omit Content-Disposition.

Pin one immutable file per response. Set a strong opaque ETag that changes
with the bytes, active version, recipe or local access context.
Never expose a session credential or source fingerprint.
Before display, send X-Preview-Check on this same GET with the original
ETag and access headers. Accept only 204. Otherwise cancel and clear the
attempt. Never display a late response after locking or leaving.

Pin the first response's ETag and total length for this reader attempt.
Use If-Range on later slices. Check the tag, length and requested interval
before joining bytes. A full response replaces all fragments. On a changed
or missing tag, inconsistent length or wrong interval, cancel and clear
the attempt. Require a fresh open.""",
    response_class=fastapi.Response,
    openapi_extra={
        "parameters": [
            {
                "in": "header",
                "name": "X-Preview",
                "required": True,
                "schema": {"type": "string", "const": "1"},
            },
            {
                "in": "header",
                "name": "X-Preview-Check",
                "required": False,
                "description": (
                    "Check the quoted strong ETag from this attempt without "
                    "transferring\n"
                    "the file. Send once without Range or If-Range. Recheck "
                    "access and\n"
                    "readiness before comparing. A check never returns file "
                    "bytes."
                ),
                "schema": {"type": "string", "pattern": '^"[a-zA-Z0-9_-]+"$'},
            },
            {
                "in": "header",
                "name": "X-Document-Account",
                "required": False,
                "description": (
                    "Required by the access guard with a live sign-in. "
                    "Cannot enable this local-only read."
                ),
                "schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
            },
            {
                "in": "header",
                "name": "Range",
                "required": False,
                "description": (
                    "Request one byte range under RFC 9110 section 14. Use "
                    "bytes=start-end,\n"
                    "bytes=start- or bytes=-count. Positions start at zero "
                    "and include both\n"
                    "ends. Clip the end or suffix to the PDF length. Ignore "
                    "malformed,\n"
                    "repeated, multiple or unsupported ranges and return the "
                    "full PDF."
                ),
                "schema": {"type": "string"},
            },
            {
                "in": "header",
                "name": "If-Range",
                "required": False,
                "description": (
                    "Supply the exact strong ETag from this attempt. Ignore "
                    "If-Range without\n"
                    "Range. If supplied without a single strong match, "
                    "including a date or\n"
                    "weak tag, ignore Range and return the full current PDF "
                    "after access checks."
                ),
                "schema": {"type": "string"},
            },
        ]
    },
    responses={
        200: {
            "description": (
                "The full PDF when Range is absent or ignored. Content-Length "
                "counts all "
                "bytes."
            ),
            "content": _CONTENT,
            "headers": _HEADERS,
        },
        204: {
            "description": (
                "X-Preview-Check matches the current file and local access. No "
                "body."
            ),
        },
        206: {
            "description": (
                "One satisfiable byte range. Content-Length counts only the "
                "returned "
                "bytes."
            ),
            "content": _CONTENT,
            "headers": _HEADERS
            | {
                "Content-Range": {
                    "required": True,
                    "schema": {
                        "type": "string",
                        "pattern": "^bytes [0-9]+-[0-9]+/[1-9][0-9]*$",
                    },
                }
            },
        },
        401: error_responses.PROTECTED[401],
        403: error_responses.error(
            "request_not_allowed for a refused source or for a valid "
            "signed-in "
            "account on this local-only operation. With a live session, a "
            "missing, "
            "repeated, malformed or different account header still returns "
            "account_changed."
        ),
        404: error_responses.error(
            "No template has this ID, or it is in the recycle bin."
        ),
        409: error_responses.error(
            "preview_pending while preparation is queued or running. "
            "Otherwise "
            "preview_unavailable if this file is missing, stale, damaged "
            "or failed "
            "preparation, or if X-Preview-Check no longer matches."
        ),
        416: error_responses.error(
            "invalid_request for a valid single range starting at or "
            "beyond the PDF "
            "length or a zero suffix. Content-Range gives the full length."
        )
        | {
            "headers": {
                "Content-Range": {
                    "required": True,
                    "schema": {
                        "type": "string",
                        "pattern": "^bytes [*]/[1-9][0-9]*$",
                    },
                }
            }
        },
        422: error_responses.error(
            "invalid_request for an invalid template ID, any query or "
            "body, a "
            "malformed or repeated X-Preview-Check, a check combined with "
            "Range or "
            "If-Range, or a missing, repeated or invalid X-Preview header."
        ),
        503: error_responses.error(
            "storage_unavailable if the store is unavailable, or "
            "server_busy if no "
            "transfer slot is free."
        ),
    },
)
async def get_preview(
    template_id: uuid.UUID,
    request: fastapi.Request,
    settings: dependencies.SettingsDep,
    store: dependencies.StoreDep,
    slots: dependencies.BlankTransfers,
) -> fastapi.Response:
    """Returns the requested blank PDF or a display check."""
    reader = gallery_reader.Reader(store, settings.data_directory)
    return await preview.Transfer(
        request, reader, template_id, slots
    ).response()
