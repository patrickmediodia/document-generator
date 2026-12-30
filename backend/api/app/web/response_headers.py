"""Adds the security and caching headers to every answer."""

import re

from starlette import datastructures
from starlette import requests
from starlette import responses
from starlette import types

from app.authentication import installation

# Fluent UI adds empty style elements and fills them from script, so the only
# style allowed beside the app's own files is the empty text, by its hash.
_CONTENT_SECURITY_POLICY = (
    "default-src 'none'; "
    "script-src 'self'; "
    "style-src 'self' 'sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU='; "
    "connect-src 'self'; "
    "img-src 'self'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)
_SECURITY_HEADERS = {
    "content-security-policy": _CONTENT_SECURITY_POLICY,
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
}


# A plain file name directly under /assets/. Anything else, such as "..", could
# lead to the page. The build puts a hash of the content in each of these names.
_HASHED_FILE = re.compile(r"/assets/[\w-][\w.-]*")


def _caching(path: str, status: int) -> str:
    if status >= 400 or path == "/api" or path.startswith("/api/"):
        return "no-store"
    if _HASHED_FILE.fullmatch(path) and status in {200, 206, 304}:
        return "public, max-age=31536000, immutable"
    return "no-cache"


def _is_page(path: str, status: int, content_type: str) -> bool:
    if path.lstrip("/").partition("/")[0] in {"api", "assets"}:
        return False
    # A 304 omits Content-Type and updates the cached page's policy.
    return status == 304 or content_type.startswith("text/html")


def _secure(
    scope: types.Scope,
    status: int,
    headers: datastructures.MutableHeaders,
    paths_without_policy: frozenset[str],
) -> None:
    headers.update(_SECURITY_HEADERS)
    if scope["path"] in paths_without_policy:
        del headers["content-security-policy"]
    elif _is_page(scope["path"], status, headers.get("content-type", "")) and (
        site := installation.active(requests.Request(scope))
    ):
        headers["content-security-policy"] += (
            f"; frame-src {site.config.address}/api/downloads/"
        )


class ResponseHeaders:
    """Middleware that sets the headers, also when the application fails."""

    def __init__(
        self, app: types.ASGIApp, paths_without_policy: frozenset[str]
    ) -> None:
        """Wraps an application.

        Args:
            app: The application whose answers get the headers.
            paths_without_policy: The paths whose answers get every header but
                the content security policy.
        """
        self._app = app
        self._paths_without_policy = paths_without_policy

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        """Passes a request on and adds the headers to its answer.

        A route's own Cache-Control is kept.

        Args:
            scope: The connection.
            receive: Gives what the client sends.
            send: Takes what goes to the client.

        Raises:
            Exception: Whatever the application raised, after answering 500 if
                no answer had started.
        """
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        started = False

        async def send_with_headers(message: types.Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = datastructures.MutableHeaders(scope=message)
                _secure(
                    scope,
                    message["status"],
                    headers,
                    self._paths_without_policy,
                )
                headers.setdefault(
                    "cache-control",
                    _caching(scope["path"], message["status"]),
                )
            await send(message)

        try:
            await self._app(scope, receive, send_with_headers)
        except Exception:
            # The server's own 500 is made outside every middleware, where it
            # would have no headers.
            if not started:
                failure = responses.PlainTextResponse(
                    "Internal Server Error", 500
                )
                await failure(scope, receive, send_with_headers)
            raise
