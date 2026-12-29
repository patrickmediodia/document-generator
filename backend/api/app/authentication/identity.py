"""Turns verified OpenID claims into an identity for this installation."""

from collections.abc import Mapping
import hmac
import time

from app import api_models
from app.authentication import registry
from app.authentication import settings

MAX_AGE = 43200


def _counted(value: str) -> bytes:
    data = value.encode()
    return len(data).to_bytes(4) + data


def _tag(config: settings.Settings, subject: str) -> str:
    data = _counted(config.issuer) + _counted(subject)
    return hmac.digest(config.key, data, "sha256").hex()


def _expiry(claims: Mapping[str, object]) -> int:
    now = time.time()
    login = claims.get("auth_time")
    issued = claims.get("iat")
    expires = claims.get("exp")
    if not (
        isinstance(login, int)
        and isinstance(issued, int)
        and isinstance(expires, int)
        and login <= issued <= now < expires
        and now < login + MAX_AGE
    ):
        raise ValueError
    return login + MAX_AGE


def session(
    claims: Mapping[str, object], config: settings.Settings
) -> registry.Session:
    """Checks the account, login time and both groups.

    Returns:
        A session ending twelve hours after login at the provider.

    Raises:
        ValueError: The token does not identify a recent login for this app.
        PermissionError: The account lacks the required group.
    """
    expires = _expiry(claims)
    subject = claims.get("sub")
    sid = claims.get("sid")
    if not isinstance(subject, str) or not subject or "events" in claims:
        raise ValueError
    if sid is not None and (not isinstance(sid, str) or not sid):
        raise ValueError
    if claims.get("aud") not in (config.client_id, [config.client_id]):
        raise ValueError
    groups = claims.get("groups")
    if (
        not isinstance(groups, list)
        or not all(isinstance(g, str) for g in groups)
        or config.group not in groups
    ):
        raise PermissionError
    name = claims.get("name")
    person = api_models.Person(
        name=name if isinstance(name, str) and name else "Signed in",
        is_administrator=config.administrators in groups,
        account_tag=_tag(config, subject),
    )
    return registry.Session(subject, sid, person, expires)
