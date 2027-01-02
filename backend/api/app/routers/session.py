"""Declares the browser session and provider operations."""

import fastapi

from app import api_models
from app.authentication import browser
from app.authentication import logout
from app.routers import error_responses
from app.web import dependencies
from app.web import local_source

router = fastapi.APIRouter(
    prefix="/api/session",
    dependencies=[fastapi.Depends(local_source.require_local_source)],
    responses={
        403: error_responses.error("The request came from another host.")
    },
)


@router.get(
    "",
    operation_id="get_session_api_session_get",
    response_model_exclude_unset=True,
    description="Says whether sign-in is on, and who is signed in. "
    "It needs no sign-in.",
)
async def get_session(request: fastapi.Request) -> api_models.Session:
    """Returns the current session."""
    return browser.current(request)


@router.get(
    "/login",
    operation_id="start_sign_in_api_session_login_get",
    status_code=303,
    response_class=fastapi.Response,
    response_description="The provider's address, or the page's.",
    description="For a browser to open, not to fetch. Leads to the provider, "
    "and in the end to the page at `/`. If signing in fails, the page's "
    "address has `sign_in` with `failed`, `not_allowed` or `unavailable`. "
    "Without sign-in, it leads to the page at once. With the sign-in "
    "chooser, which `sign_in_chooser` of `/api/session` reports, a request "
    "without `method` leads to the page at `/sign-in`, and one with `method` "
    "leads to the provider. An unknown or repeated `method` starts no sign-in "
    "and fails with `failed`. Without the chooser, `method` has no effect.",
    openapi_extra={
        "parameters": [
            {
                "in": "query",
                "name": "method",
                "required": False,
                "description": "How to sign in, as chosen on the page at "
                "`/sign-in`. `microsoft` is a Microsoft account and `local` "
                "is an account made for the app. It is a preference and "
                "gives no access.",
                "schema": {"type": "string", "enum": ["microsoft", "local"]},
            }
        ]
    },
)
async def start_sign_in(request: fastapi.Request) -> fastapi.Response:
    """Returns the redirect to the provider or the page."""
    return await browser.start(request)


@router.get(
    "/callback",
    operation_id="finish_sign_in_api_session_callback_get",
    status_code=303,
    response_class=fastapi.Response,
    response_description="The page's address.",
    description="Where the provider sends the browser back to. "
    "Only the provider uses it.",
)
async def finish_sign_in(
    request: fastapi.Request, store: dependencies.StoreDep
) -> fastapi.Response:
    """Returns the redirect to the page after sign-in."""
    return await browser.finish(request, store)


@router.post(
    "/logout",
    operation_id="sign_out_api_session_logout_post",
    status_code=204,
    responses={403: error_responses.FORBIDDEN},
    openapi_extra=error_responses.ACCOUNT,
    description="Ends this browser's session in the app, if there is one. "
    "The session at the provider stays.",
)
async def sign_out(request: fastapi.Request) -> fastapi.Response:
    """Returns the acknowledgement of sign-out."""
    return browser.leave(request)


@router.post(
    "/backchannel-logout",
    operation_id="end_sessions_api_session_backchannel_logout_post",
    response_class=fastapi.Response,
    response_description="The sessions have ended, or there were none.",
    description="Ends the sessions that a signed logout token names. "
    "Only the provider uses it, as OpenID Connect Back-Channel Logout 1.0 "
    "says.",
    responses={
        400: error_responses.error(
            "The token is missing, invalid or was used before."
        ),
        413: error_responses.error("The request is over 16 KB."),
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/x-www-form-urlencoded": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "logout_token": {
                                "title": "Logout Token",
                                "type": "string",
                            }
                        },
                        "required": ["logout_token"],
                    }
                }
            },
        }
    },
)
async def end_sessions(request: fastapi.Request) -> fastapi.Response:
    """Returns the acknowledgement or refusal of the logout."""
    return await logout.end_sessions(request)
