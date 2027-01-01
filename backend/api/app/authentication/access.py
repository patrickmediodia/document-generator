"""Applies the installation's request policy before any API reads a body."""

import hmac
import re
import urllib.parse

import fastapi
from starlette import types
from starlette.middleware import sessions

from app import api_models
from app.authentication import installation
from app.web import exception_handlers
from app.web import local_source

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class Access:
    """Installs the login cookie and settings for one server lifetime."""

    def __init__(self, app: types.ASGIApp) -> None:
        """Wraps the app before routing and body processing."""
        self._app = app

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        """Checks the original headers before invoking a handler."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        request = fastapi.Request(scope)
        app = self._app
        if site := installation.active(request):
            denied = _denial(request, site)
            if denied:
                await denied(scope, receive, send)
                return
            if scope["path"] in {"/api/session/login", "/api/session/callback"}:
                app = sessions.SessionMiddleware(
                    self._app,
                    secret_key=site.cookie_key,
                    session_cookie="__Host-login",
                    max_age=600,
                    https_only=True,
                )
        if _preview(request):
            if not site and not local_source.permits_preview(request):
                denied = exception_handlers.refusal(
                    api_models.ErrorCode.REQUEST_NOT_ALLOWED,
                    "Open the preview on the local app with sign-in off.",
                )
                await denied(scope, receive, send)
                return
            if scope["path"].endswith("/"):
                await fastapi.Response(status_code=404)(scope, receive, send)
                return
        await app(scope, receive, send)


def _attachment(request: fastapi.Request) -> bool:
    return request.method == "GET" and request.scope["path"].startswith(
        "/api/downloads/"
    )


def _preview(request: fastapi.Request) -> bool:
    return request.method == "GET" and bool(
        re.fullmatch(
            r"/api/templates/[^/]+/(?:preview|thumbnail)/*",
            request.scope["path"],
        )
    )


def _source(request: fastapi.Request, address: str) -> bool:
    headers = request.headers
    if headers.getlist("host") != [urllib.parse.urlsplit(address).netloc]:
        return False
    if _attachment(request):
        return (
            headers.getlist("origin") in ([], [address])
            and headers.getlist("sec-fetch-site") == ["same-origin"]
            and headers.getlist("sec-fetch-mode") == ["navigate"]
            and headers.getlist("sec-fetch-dest") == ["iframe"]
        )
    if _preview(request):
        return headers.getlist("origin") in ([], [address]) and headers.getlist(
            "sec-fetch-site"
        ) in ([], ["same-origin"])
    if (
        request.method == "GET"
        or request.scope["path"] == "/api/session/backchannel-logout"
    ):
        return True
    origins = headers.getlist("origin")
    sites = headers.getlist("sec-fetch-site")
    return (
        bool(origins or sites)
        and origins in ([], [address])
        and sites in ([], ["same-origin"])
    )


def _denial(
    request: fastapi.Request, site: installation.Installation
) -> fastapi.Response | None:
    path = request.scope["path"]
    # A path with a line break still reaches its route, but no rule below
    # that matches on the path.
    if _CONTROL.search(path):
        return fastapi.Response(status_code=404)
    if path == "/api/health" and request.method == "GET":
        return None
    if not _source(request, site.config.address):
        return exception_handlers.refusal(
            api_models.ErrorCode.REQUEST_NOT_ALLOWED,
            "Open the app at its public address and try again.",
            403,
        )
    if _attachment(request):
        return None
    if not path.startswith("/api/") or path in {
        "/api/session",
        "/api/session/login",
        "/api/session/callback",
        "/api/session/backchannel-logout",
    }:
        return None
    return _check_account(request, site)


def _check_account(
    request: fastapi.Request, site: installation.Installation
) -> fastapi.Response | None:
    session = site.registry.get(installation.key(request))
    if session is None:
        if request.scope["path"] == "/api/session/logout":
            return None
        return exception_handlers.refusal(
            api_models.ErrorCode.LOGIN_REQUIRED, "Sign in and try again.", 401
        )
    tags = request.headers.getlist("x-document-account")
    if len(tags) != 1 or not hmac.compare_digest(
        tags[0].encode(), session.person.account_tag.encode()
    ):
        return exception_handlers.refusal(
            api_models.ErrorCode.ACCOUNT_CHANGED,
            "The signed-in account changed. Open the page again.",
            403,
        )
    request.state.session = session
    return None
