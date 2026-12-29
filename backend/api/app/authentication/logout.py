"""Checks OpenID Connect back-channel logout messages."""

import asyncio
from collections.abc import Mapping
import time
import urllib.parse

from authlib.common import errors
import fastapi
import httpx2
from joserfc import errors as jose_errors
from joserfc import jwk
from joserfc import jwt

from app import api_models
from app.authentication import installation
from app.processing import uploads
from app.web import exception_handlers

_EVENT = "http://schemas.openid.net/event/backchannel-logout"


def _valid_time(claims: Mapping[str, object]) -> bool:
    now = time.time()
    issued = claims.get("iat")
    expires = claims.get("exp", now + 1)
    earliest = claims.get("nbf", 0)
    return (
        isinstance(issued, int)
        and now - 180 <= issued <= now
        and isinstance(expires, (int, float))
        and expires > now
        and isinstance(earliest, int)
        and earliest <= now
    )


def _revoke(
    site: installation.Installation, claims: Mapping[str, object]
) -> bool:
    if (
        claims.get("iss") != site.config.issuer
        or claims.get("aud")
        not in (site.config.client_id, [site.config.client_id])
        or "nonce" in claims
        or not _valid_time(claims)
    ):
        return False
    events = claims.get("events")
    if not isinstance(events, dict) or events.get(_EVENT) != {}:
        return False
    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti:
        return False
    subject = claims.get("sub")
    sid = claims.get("sid")
    if subject is not None and (not isinstance(subject, str) or not subject):
        return False
    if sid is not None and (not isinstance(sid, str) or not sid):
        return False
    return bool(subject or sid) and site.registry.revoke(jti, subject, sid)


async def _verify(site: installation.Installation, body: bytes) -> bool:
    form = urllib.parse.parse_qs(body.decode("ascii"), keep_blank_values=True)
    tokens = form.get("logout_token", [])
    if len(tokens) != 1 or tokens[0].count(".") != 2:
        return False
    async with asyncio.timeout(5):
        await site.discover()
        keys = jwk.KeySet.import_key_set(await site.provider.fetch_jwk_set())
    try:
        token = jwt.decode(tokens[0], keys, algorithms=["RS256"])
    except jose_errors.InvalidKeyIdError:
        keys = await site.refresh_logout_keys()
        token = jwt.decode(tokens[0], keys, algorithms=["RS256"])
    return _revoke(site, token.claims)


async def end_sessions(request: fastapi.Request) -> fastapi.Response:
    """Ends sessions only after checking the provider's signed request.

    Returns:
        Acknowledgement or a refusal that reveals no session details.
    """
    site = installation.active(request)
    media = request.headers.get("content-type", "").partition(";")[0].strip()
    try:
        # Reserve up to five extra seconds for a rate-limited key refresh.
        async with asyncio.timeout(10):
            async with asyncio.timeout(5):
                body = await uploads.read_within(request, 16384)
            if body is None:
                return exception_handlers.refusal(
                    api_models.ErrorCode.INVALID_REQUEST,
                    "The logout request exceeds 16 KB.",
                    413,
                )
            if (
                site
                and media.lower() == "application/x-www-form-urlencoded"
                and await _verify(site, body)
            ):
                return fastapi.Response(status_code=200)
    except (
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        RuntimeError,
        OverflowError,
        TimeoutError,
        jose_errors.JoseError,
        httpx2.HTTPError,
        errors.AuthlibBaseError,
    ):
        pass
    return exception_handlers.refusal(
        api_models.ErrorCode.INVALID_REQUEST, "Invalid logout token.", 400
    )
