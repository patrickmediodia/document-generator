"""Verifies signed back-channel logout messages and their exact reach."""

from fastapi import testclient
from joserfc import jwk
from joserfc import jwt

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
