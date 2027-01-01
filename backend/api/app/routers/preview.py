"""Declares reads of stored previews."""

import uuid

import fastapi

from app import png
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
    "ETag": {
        "required": True,
        "schema": {"type": "string", "pattern": '^"[a-zA-Z0-9_-]+"$'},
    },
}
_PDF_CONTENT = {
    "application/pdf": {"schema": {"type": "string", "format": "binary"}}
}
_CHECK_HEADERS = [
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
            "Required with a live sign-in. Use the account_tag that the page "
            "opened the work with."
        ),
        "schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    },
]
_ACCESS = """\
With sign-in off, only the app on this computer may read. Check the local
Host and browser source first.
With sign-in on, every signed-in member may read this file of any active
template. Require the configured public host, a live session and the
matching X-Document-Account header. Origin, when present, must be the
public origin, and Sec-Fetch-Site, when present, must be same-origin.
In both modes, check access before looking up the template or its file.
This includes display checks and range requests.
Before each release, verify access, the active template version
and its current rendering recipe. A release is a response start, a display
check or a further piece of the body. With sign-in on, access means the
same live session and account that began the request. Sign-out,
back-channel logout or expiry stops a running transfer before its next
piece and frees its transfer slot. Stop sending
if these checks fail. All responses carry Cache-Control: no-store,
X-Content-Type-Options: nosniff and Cross-Origin-Resource-Policy: same-origin.
Omit Content-Disposition.

Pin one immutable file per response. Set a strong opaque ETag that changes
with the bytes, active version, recipe or access context. With sign-in on,
the session is part of that context, so a tag works only in the session
that received it. X-Preview-Check with a tag from another session,
also a new one of the same account, gets 409 preview_unavailable.
Never expose a session credential or source fingerprint.
Before display, send X-Preview-Check on this same GET with the original
ETag and access headers. Accept only 204. Otherwise cancel and clear the
attempt. Never display a late response after locking or leaving."""
_COMMON_RESPONSES: dict[int | str, dict[str, object]] = {
    204: {
        "description": (
            "X-Preview-Check matches the current file and access. No body."
        ),
    },
    401: error_responses.PROTECTED[401],
    403: error_responses.error(
        "request_not_allowed for a refused host or browser source. "
        "account_changed when a live session needs an account header and it "
        "is missing, repeated, malformed or different."
    ),
    404: error_responses.error(
        "No template has this ID, or it is in the recycle bin."
    ),
    503: error_responses.error(
        "storage_unavailable if the store is unavailable, or server_busy. "
        "With sign-in on, server_busy applies when this person, across all "
        "their sessions, or the installation already has its configured "
        "number of stored previews, thumbnails and display checks in "
        "progress, by default 5 for a person and 20 for the installation. "
        "With sign-in on, the message says whether it is this person's own "
        "limit and nothing about other people. A display check can then get "
        "it too. With sign-in off, it applies when no transfer slot is free."
    ),
}
_CONFLICT = (
    "preview_pending while preparation is queued or running. Otherwise "
    "preview_unavailable if this file is missing, stale, damaged or "
    "failed preparation, or if X-Preview-Check no longer matches."
)
_INVALID = (
    "invalid_request for an invalid template ID, any query or body, a "
    "malformed or repeated X-Preview-Check, a check combined with Range "
    "or If-Range, or a missing, repeated or invalid"
)
_PDF_HEADERS = _HEADERS | {
    "Accept-Ranges": {
        "required": True,
        "schema": {"type": "string", "const": "bytes"},
    },
    "Content-Length": {
        "required": True,
        "schema": {"type": "integer", "minimum": 1, "maximum": 26214400},
    },
}


@router.get(
    "/{template_id}/preview",
    description=f"""\
Returns the stored PDF of the template as uploaded, without content
coding. It can show values that the upload holds, and never submitted
answers. It has at most 25 MiB.
Supply no answers, query or body. This read never starts conversion.
{_ACCESS}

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
            *_CHECK_HEADERS,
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
        **_COMMON_RESPONSES,
        409: error_responses.error(_CONFLICT),
        422: error_responses.error(_INVALID + " X-Preview header."),
        200: {
            "description": (
                "The full PDF when Range is absent or ignored. Content-Length "
                "counts all "
                "bytes."
            ),
            "content": _PDF_CONTENT,
            "headers": _PDF_HEADERS,
        },
        206: {
            "description": (
                "One satisfiable byte range. Content-Length counts only the "
                "returned "
                "bytes."
            ),
            "content": _PDF_CONTENT,
            "headers": _PDF_HEADERS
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
    },
)
async def get_preview(
    template_id: uuid.UUID,
    request: fastapi.Request,
    worker: dependencies.GalleryDep,
    slots: dependencies.PreviewTransfers,
) -> fastapi.Response:
    """Returns the requested PDF or a display check."""
    return await preview.Transfer(
        request, worker.reader, template_id, slots
    ).response()


@router.get(
    "/{template_id}/thumbnail",
    description=f"""\
Returns a stored PNG of page one of the same Word copy used for the PDF.
It can show values that the upload holds, and never submitted answers.
Send the full PNG without content coding. Ignore Range and If-Range on
file reads.
Supply no answers, query or body. This read never starts conversion.
{_ACCESS}""",
    response_class=fastapi.Response,
    openapi_extra={
        "parameters": [
            {
                "in": "header",
                "name": "X-Thumbnail",
                "required": True,
                "schema": {"type": "string", "const": "1"},
            },
            *_CHECK_HEADERS,
        ]
    },
    responses={
        **_COMMON_RESPONSES,
        200: {
            "description": "A PNG of at most 512 by 512 pixels and 128 KiB.",
            "content": {
                "image/png": {"schema": {"type": "string", "format": "binary"}}
            },
            "headers": _HEADERS
            | {
                "Content-Length": {
                    "required": True,
                    "schema": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": png.MAX_BYTES,
                    },
                },
            },
        },
        409: error_responses.error(
            _CONFLICT + " A failed thumbnail leaves a ready PDF readable."
        ),
        422: error_responses.error(_INVALID + " X-Thumbnail header."),
    },
)
async def get_thumbnail(
    template_id: uuid.UUID,
    request: fastapi.Request,
    worker: dependencies.GalleryDep,
    slots: dependencies.PreviewTransfers,
) -> fastapi.Response:
    """Returns the stored first page or a display check."""
    return await preview.Transfer(
        request, worker.reader, template_id, slots, picture=True
    ).response()
