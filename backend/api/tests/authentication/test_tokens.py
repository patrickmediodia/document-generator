"""Checks authentic and substituted credentials across the code exchange."""

import logging
import time

from fastapi import testclient
from joserfc import jwk
import pytest

from app import api_models
from authentication import provider


def test_wrong_claims(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Each token has a real signature but does not identify this login."""
    cases: list[tuple[str, object]] = [
        ("iss", "https://other.example.org/"),
        ("aud", "other"),
        ("aud", ["app", "other"]),
        ("azp", "other"),
        ("nonce", "other"),
        ("nonce", None),
        ("exp", issuer.now - 1),
        ("iat", issuer.now + 600),
        ("auth_time", None),
        ("auth_time", issuer.now - 43200),
        ("sub", None),
        ("at_hash", "wrong"),
        ("events", {"http://schemas.openid.net/event/backchannel-logout": {}}),
    ]
    for claim, value in cases:
        issuer.claims = {claim: value}
        assert issuer.login(site) == "/?sign_in=failed", claim
        assert site.get("/api/session").json()["person"] is None
    for groups in (None, [], ["other"], "staff", ["staff", False]):
        issuer.claims = {"groups": groups}
        assert issuer.login(site) == "/?sign_in=not_allowed"
    issuer.claims = {}
    assert issuer.login(site) == "/"


def test_signatures(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Checks algorithms and key ownership for both token kinds."""
    for algorithm in ("HS256", "none", "RS384"):
        issuer.algorithm = algorithm
        assert issuer.login(site) == "/?sign_in=failed"
    issuer.algorithm = "RS256"
    issuer.signer = jwk.RSAKey.generate_key()
    assert issuer.login(site) == "/?sign_in=failed"


def test_state(site: testclient.TestClient, issuer: provider.Provider) -> None:
    """Rejects a replay even with both the original login cookie and code."""
    callback = "/api/session/callback"
    state = issuer.start(site)
    cookie = site.cookies["__Host-login"]
    params = {"state": state, "code": "made-up"}
    assert site.get(callback, params=params).headers["location"] == "/"
    site.cookies.clear()
    site.cookies.set("__Host-login", cookie)
    assert (
        site.get(callback, params=params).headers["location"]
        == "/?sign_in=failed"
    )
    site.cookies.clear()
    issuer.start(site)
    assert (
        site.get(callback, params=params).headers["location"]
        == "/?sign_in=failed"
    )


def test_logs(
    site: testclient.TestClient,
    issuer: provider.Provider,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks sensitive values in a successful and a failed exchange."""
    caplog.set_level(logging.DEBUG)
    issuer.claims["groups"] = ["staff", "admins"]
    assert issuer.login(site) == "/"
    response = site.get("/api/session")
    person = api_models.Session.model_validate_json(response.content).person
    assert person and person.is_administrator
    assert (
        "subject-1" not in response.text
        and provider.ISSUER not in response.text
    )
    token = issuer.token
    issuer.claims["groups"] = []
    assert issuer.login(site) == "/?sign_in=not_allowed"
    for sensitive in [
        token,
        issuer.token,
        person.account_tag,
        person.name,
        "made-up-client-secret",
        "made-up-access",
        "subject-1",
    ]:
        assert sensitive not in caplog.text


def test_provider_outage(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Bounds waiting at discovery and exchange, without losing other users."""
    issuer.unavailable = True
    assert (
        site.get("/api/session/login").headers["location"]
        == "/?sign_in=unavailable"
    )
    issuer.unavailable = False
    issuer.silent = True
    started = time.monotonic()
    assert (
        site.get("/api/session/login").headers["location"]
        == "/?sign_in=unavailable"
    )
    assert time.monotonic() - started < 10
    issuer.silent = False
    assert issuer.login(site) == "/"
    previous = site.cookies["__Host-session"]
    site.cookies.clear()
    state = issuer.start(site)
    issuer.unavailable = True
    callback = "/api/session/callback"
    response = site.get(callback, params={"code": "code", "state": state})
    assert response.headers["location"] == "/?sign_in=unavailable"
    issuer.unavailable = False
    state = issuer.start(site)
    issuer.silent = True
    started = time.monotonic()
    response = site.get(callback, params={"code": "code", "state": state})
    assert response.headers["location"] == "/?sign_in=unavailable"
    assert time.monotonic() - started < 10
    site.cookies.set("__Host-session", previous)
    assert site.get("/api/session").json()["person"]


def test_outage_after_discovery(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Checks availability before redirecting even after a successful login."""
    assert issuer.login(site) == "/"
    issuer.unavailable = True
    location = site.get("/api/session/login").headers["location"]
    assert location == "/?sign_in=unavailable"
    assert site.get("/api/session").json()["person"]
