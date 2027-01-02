"""Handles the browser's session and its sign-in redirects."""

import asyncio
import logging
import time

from authlib.common import errors as authlib_errors
from authlib.oidc import core
import fastapi
from fastapi import concurrency
from fastapi import responses
import httpx2
from joserfc import errors as jose_errors

from app import api_models
from app import errors
from app.authentication import identity
from app.authentication import installation
from app.authentication import registry
from app.library import template_store
from app.library.database import values

_LOG = logging.getLogger("uvicorn.error")
_UNAVAILABLE = (TimeoutError, httpx2.HTTPError, errors.StorageError)
_INVALID = (
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    RuntimeError,
    OverflowError,
    authlib_errors.AuthlibBaseError,
    jose_errors.JoseError,
)


def current(request: fastapi.Request) -> api_models.Session:
    """Returns the current session."""
    site = installation.active(request)
    session = site.registry.get(installation.key(request)) if site else None
    answer = api_models.Session(
        sign_in=site is not None, person=session.person if session else None
    )
    if site and site.config.chooser:
        answer.sign_in_chooser = True
    return answer


def _error(reason: str, error: Exception) -> fastapi.Response:
    _LOG.warning("Sign-in %s (%s)", reason, type(error).__name__)
    return responses.RedirectResponse("/?sign_in=" + reason, 303)


async def start(request: fastapi.Request) -> fastapi.Response:
    """Returns the redirect that opens sign-in or reports a failure."""
    site = installation.active(request)
    if not site:
        return responses.RedirectResponse("/", 303)
    hint = {}
    if site.config.chooser:
        methods = request.query_params.getlist("method")
        if not methods:
            return responses.RedirectResponse("/sign-in", 303)
        if methods not in (["microsoft"], ["local"]):
            return _error("failed", ValueError())
        hint["studio_entry"] = methods[0]
    request.session.clear()
    try:
        async with asyncio.timeout(5):
            await site.discover(refresh=True)
            redirect = await site.provider.authorize_redirect(
                request,
                site.config.address + "/api/session/callback",
                max_age=identity.MAX_AGE,
                **hint,
            )
        # A cross-site callback will not have the Strict session cookie.
        request.session["generation"] = site.registry.generation()
        request.session["previous"] = installation.key(request)
        redirect.status_code = 303
        return redirect
    except _UNAVAILABLE as error:
        return _error("unavailable", error)
    except _INVALID as error:
        return _error("failed", error)


async def _exchange(
    site: installation.Installation, request: fastapi.Request
) -> registry.Session:
    params = request.query_params
    if len(params.getlist("code")) != 1 or not params["code"]:
        raise ValueError
    if params.getlist("iss") not in ([], [site.config.issuer]):
        raise ValueError
    async with asyncio.timeout(5):
        token = await site.provider.authorize_access_token(request, leeway=0)
    user = token.get("userinfo")
    if not isinstance(user, core.UserInfo) or not token.get("access_token"):
        raise ValueError
    return identity.session(user, site.config)


def _clear(response: fastapi.Response) -> fastapi.Response:
    response.delete_cookie(
        registry.COOKIE, secure=True, httponly=True, samesite="strict"
    )
    return response


def account(
    site: installation.Installation, session: registry.Session
) -> values.Account:
    """Returns the verified identity and role for library operations."""
    return values.Account(
        site.config.issuer,
        session.subject,
        session.person.name,
        session.person.is_administrator,
    )


async def finish(
    request: fastapi.Request, store: template_store.TemplateStore
) -> fastapi.Response:
    """Returns the redirect that sets or clears the browser's cookie."""
    site = installation.active(request)
    if not site:
        return responses.RedirectResponse("/", 303)
    state = request.query_params.getlist("state")
    if (
        len(state) != 1
        or not await site.provider.framework.get_state_data(
            request.session, state[0]
        )
        or not site.registry.consume(state[0])
    ):
        return _error("failed", ValueError())
    site.registry.close(installation.key(request))
    site.registry.close(request.session.pop("previous", ""))
    try:
        session = await _exchange(site, request)
        await concurrency.run_in_threadpool(
            store.database.rename_uploader, account(site, session)
        )
        cookie = site.registry.open(session, request.session["generation"])
    except PermissionError as error:
        return _clear(_error("not_allowed", error))
    except _UNAVAILABLE as error:
        return _clear(_error("unavailable", error))
    except _INVALID as error:
        return _clear(_error("failed", error))
    finally:
        request.session.clear()
    response = responses.RedirectResponse("/", 303)
    response.set_cookie(
        registry.COOKIE,
        cookie,
        secure=True,
        httponly=True,
        samesite="strict",
        max_age=session.expires - int(time.time()),
    )
    return response


def leave(request: fastapi.Request) -> fastapi.Response:
    """Returns the acknowledgement after signing this browser out."""
    response = fastapi.Response(status_code=204)
    if site := installation.active(request):
        site.registry.close(installation.key(request))
        _clear(response)
    return response
