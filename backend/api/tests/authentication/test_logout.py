"""Verifies signed back-channel logout messages and their exact reach."""

import asyncio
import concurrent.futures
import time

from fastapi import testclient
from joserfc import jwk
from joserfc import jwt
import pytest

from authentication import provider

_PATH = "/api/session/backchannel-logout"
_EVENT = "http://schemas.openid.net/event/backchannel-logout"


def _send(site: testclient.TestClient, token: str) -> int:
    return site.post(_PATH, data={"logout_token": token}).status_code


def _session(site: testclient.TestClient, cookie: str) -> bool:
    result = site.get(
        "/api/session", headers={"cookie": "__Host-session=" + cookie}
    )
    return result.json()["person"] is not None


def _claims(issuer: provider.Provider) -> dict[str, object]:
    return {
        "iss": provider.ISSUER,
        "aud": "app",
        "iat": issuer.now,
        "jti": "log-1",
        "sid": "first",
        "events": {_EVENT: {}},
    }


def _sign(claims: dict[str, object]) -> str:
    return jwt.encode({"alg": "RS256"}, claims, provider.KEY)


def test_end(site: testclient.TestClient, issuer: provider.Provider) -> None:
    """Ends one browser, then all remaining sessions of one subject."""
    cookies = []
    for subject, sid in [
        ("subject-1", "first"),
        ("subject-1", "second"),
        ("subject-2", "third"),
    ]:
        site.cookies.clear()
        issuer.claims = {"sub": subject, "sid": sid}
        assert issuer.login(site) == "/"
        cookies.append(str(site.cookies["__Host-session"]))
    token = _sign(_claims(issuer))
    assert _send(site, token) == 200
    assert _send(site, token) == 400
    assert [_session(site, c) for c in cookies] == [False, True, True]
    claims = _claims(issuer)
    del claims["sid"]
    assert (
        _send(site, _sign(claims | {"jti": "log-2", "sub": "subject-1"})) == 200
    )
    assert [_session(site, c) for c in cookies] == [False, False, True]


def test_invalid(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Refuses a malformed or foreign token without consuming the real one."""
    assert issuer.login(site) == "/"
    claims = _claims(issuer)
    faults: list[dict[str, object]] = [
        {"iat": issuer.now - 181},
        {"exp": issuer.now - 1},
        {"iat": issuer.now + 600},
        {"iss": "foreign"},
        {"aud": ["app", "other"]},
        {"aud": "foreign"},
        {"nonce": "id"},
        {"events": {}},
        {"events": {_EVENT: False}},
        {"sid": None},
        {"jti": ""},
    ]
    for changes in faults:
        assert _send(site, _sign(claims | changes)) == 400
    assert (
        _send(
            site,
            jwt.encode({"alg": "RS256"}, claims, jwk.RSAKey.generate_key()),
        )
        == 400
    )
    for algorithm in ("HS256", "none", "RS384"):
        assert _send(site, provider.sign(claims, algorithm)) == 400
    assert _send(site, issuer.token) == 400
    assert _send(site, "bad") == 400
    assert _send(site, "a" * 16384) == 413
    assert _session(site, str(site.cookies["__Host-session"]))
    assert _send(site, _sign(claims)) == 200


def test_rotation(
    site: testclient.TestClient,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ends an existing session after a signing key change without a login."""
    assert issuer.login(site) == "/"
    key = jwk.RSAKey.generate_key()
    key.ensure_kid()
    monkeypatch.setattr(provider, "KEY", key)
    token = jwt.encode({"alg": "RS256", "kid": key.kid}, _claims(issuer), key)
    assert _send(site, token) == 200
    assert not site.get("/api/session").json()["person"]
    assert _send(site, token) == 400


def test_successive_rotations(
    site: testclient.TestClient,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Processes both key changes without requiring logout redelivery."""
    assert issuer.login(site) == "/"
    cookie = str(site.cookies["__Host-session"])
    for sid in ("other", "first"):
        key = jwk.RSAKey.generate_key()
        key.ensure_kid()
        monkeypatch.setattr(provider, "KEY", key)
        claims = _claims(issuer) | {"sid": sid, "jti": sid}
        token = jwt.encode({"alg": "RS256", "kid": key.kid}, claims, key)
        assert _send(site, token) == 200
        assert _session(site, cookie) == (sid == "other")


def test_unpublished_key(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Limits key requests and keeps the session until a trusted logout."""
    assert issuer.login(site) == "/"
    requests = issuer.key_requests
    key = jwk.RSAKey.generate_key()
    tokens = [
        jwt.encode({"alg": "RS256", "kid": kid}, _claims(issuer), key)
        for kid in ("unknown", "unrelated", "another")
    ]
    started = time.monotonic()
    assert _send(site, tokens[0]) == 400
    assert issuer.key_requests == requests + 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        pending = [pool.submit(_send, site, token) for token in tokens[1:]]
        assert [response.result() for response in pending] == [400, 400]
    assert 5 <= time.monotonic() - started < 10
    assert issuer.key_requests == requests + 2
    assert site.get("/api/session").json()["person"]
    assert _send(site, _sign(_claims(issuer))) == 200


def test_refresh_timeout(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """A silent key endpoint gets five seconds and cannot end a session."""
    assert issuer.login(site) == "/"
    key = jwk.RSAKey.generate_key()
    token = jwt.encode({"alg": "RS256", "kid": "new"}, _claims(issuer), key)
    issuer.silent = True
    started = time.monotonic()
    assert _send(site, token) == 400
    assert 5 <= time.monotonic() - started < 10
    assert site.get("/api/session").json()["person"]


@pytest.mark.parametrize(
    ("target", "revoked"),
    [
        ({"sid": "first"}, True),
        ({"sub": "subject-1"}, True),
        ({"sid": "other"}, False),
        ({"sid": "first", "sub": "other"}, False),
    ],
)
def test_logout_during_exchange(
    site: testclient.TestClient,
    issuer: provider.Provider,
    target: dict[str, str],
    revoked: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A logout after token issuance also covers an unfinished sign-in."""
    claims = _claims(issuer)
    del claims["sid"]
    token = _sign(claims | target)

    async def revoke() -> None:
        assert await asyncio.to_thread(_send, site, token) == 200

    with monkeypatch.context() as patch:
        patch.setattr(issuer, "after_issue", revoke)
        assert issuer.login(site) == ("/?sign_in=failed" if revoked else "/")
    assert (site.get("/api/session").json()["person"] is None) == revoked
    issuer.claims["sid"] = "new"
    assert issuer.login(site) == "/"
