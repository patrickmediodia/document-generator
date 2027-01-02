"""Exercises the public session operations and browser redirects."""

import asyncio
import hmac
import pathlib
import secrets
import struct
import time
import urllib.parse
import weakref

import apps
from fastapi import testclient
import pytest

from app import api_models
from app.authentication import registry
from authentication import provider


def test_disabled(client: testclient.TestClient) -> None:
    """Keeps the page usable and ignores the account header."""
    assert client.get("/api/session").json() == {
        "sign_in": False,
        "person": None,
    }
    for path in ("login", "callback"):
        response = client.get("/api/session/" + path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/"
    client.headers["X-Document-Account"] = "invalid"
    assert client.get("/api/templates").status_code == 200
    assert client.post("/api/session/logout").status_code == 204
    assert client.post("/api/session/backchannel-logout").status_code == 400


def test_member(site: testclient.TestClient, issuer: provider.Provider) -> None:
    """Signs in, then loses access even with an old session."""
    assert site.get("/api/session").json() == {"sign_in": True, "person": None}
    assert issuer.login(site) == "/"
    person = api_models.Session.model_validate_json(
        site.get("/api/session").content
    ).person
    assert (
        person
        and person.name == "Sample Person"
        and not person.is_administrator
    )
    issuer.claims["groups"] = ["admins"]
    assert issuer.login(site) == "/?sign_in=not_allowed"
    assert site.get("/api/session").json() == {"sign_in": True, "person": None}


@pytest.mark.parametrize(
    "query", ["", "?method=local", "?method=bogus&method=microsoft"]
)
def test_method_without_chooser(
    query: str, site: testclient.TestClient
) -> None:
    """Goes to the provider as before, whatever `method` says."""
    response = site.get("/api/session/login" + query)
    redirect = urllib.parse.urlsplit(response.headers["location"])
    assert redirect.path == "/tenant/authorize"
    assert "studio_entry" not in urllib.parse.parse_qs(redirect.query)


def test_over_limit(
    site: testclient.TestClient,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Caps sessions and expires them at the provider's twelve-hour mark."""
    cookies = []
    for _ in range(21):
        site.cookies.clear()
        assert issuer.login(site) == "/"
        cookies.append(site.cookies["__Host-session"])
    site.cookies.clear()
    site.cookies.set("__Host-session", cookies[0])
    assert not site.get("/api/session").json()["person"]
    site.cookies.set("__Host-session", cookies[1])
    monkeypatch.setattr(time, "time", lambda: issuer.now + 43199)
    assert site.get("/api/session").json()["person"]
    monkeypatch.setattr(time, "time", lambda: issuer.now + 43200)
    assert not site.get("/api/session").json()["person"]


def test_restart(
    data_directory: pathlib.Path,
    tmp_path: pathlib.Path,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keeps the tag across restarts but never carries a session across."""
    issuer.claims["groups"] = ["admins", "staff"]
    monkeypatch.delenv("DOCGEN_SIGN_IN_ADMIN_GROUP")
    key = tmp_path / "account-key"
    cookie = ""
    tags = []
    for attempt in range(3):
        if attempt == 2:
            key.write_bytes(secrets.token_bytes(32))
        with testclient.TestClient(
            apps.create(data_directory),
            base_url=provider.ADDRESS,
            follow_redirects=False,
        ) as site:
            if cookie:
                site.cookies.set("__Host-session", cookie)
                assert not site.get("/api/session").json()["person"]
                site.cookies.clear()
            assert issuer.login(site) == "/"
            cookie = site.cookies["__Host-session"]
            person = api_models.Session.model_validate_json(
                site.get("/api/session").content
            ).person
            assert person and not person.is_administrator
            tags.append(person.account_tag)
            issuer_bytes = provider.ISSUER.encode()
            data = (
                struct.pack(">I", len(issuer_bytes))
                + issuer_bytes
                + b"\0\0\0\x09subject-1"
            )
            assert (
                hmac.new(key.read_bytes(), data, "sha256").hexdigest()
                == person.account_tag
            )
    assert tags[0] == tags[1] != tags[2]


def test_rejected_login(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Revokes the old session even on a callback without its Strict cookie."""
    assert issuer.login(site) == "/"
    previous = site.cookies["__Host-session"]
    state = issuer.start(site)
    site.cookies.delete("__Host-session")
    site.get(
        "/api/session/callback", params={"state": state, "error": "denied"}
    )
    site.cookies.set("__Host-session", previous)
    assert not site.get("/api/session").json()["person"]


def test_unsolicited_callback(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Only the pending transaction can sign out this browser."""
    callback = "/api/session/callback"
    assert issuer.login(site) == "/"
    response = site.get(callback, headers={"sec-fetch-site": "same-site"})
    assert "set-cookie" not in response.headers
    assert site.get("/api/session").json()["person"]

    state = issuer.start(site)
    login = site.cookies["__Host-login"]
    for params in ("", "?state=wrong", f"?state={state}&state=wrong"):
        response = site.get(callback + params)
        assert "set-cookie" not in response.headers
        assert site.get("/api/session").json()["person"]

    denied = {"state": state, "error": "denied"}
    site.get(callback, params=denied)
    assert not site.get("/api/session").json()["person"]
    assert issuer.login(site) == "/"
    site.cookies.set("__Host-login", login)
    response = site.get(callback, params=denied)
    assert "set-cookie" not in response.headers
    assert site.get("/api/session").json()["person"]


def test_idle_expiry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Releases the last identity at expiry without any further requests."""

    async def idle() -> None:
        loop = asyncio.get_running_loop()
        now = 100
        monkeypatch.setattr(loop, "time", lambda: now)
        monkeypatch.setattr(time, "time", lambda: now)
        sessions = registry.Registry()
        person = api_models.Person(
            name="Sample", is_administrator=False, account_tag="a" * 64
        )
        reference = weakref.ref(person)
        sessions.open(registry.Session("one", None, person, now + 43200), 0)
        del person
        now += 43199
        # Give the loop a turn to queue due timers and another to run them.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert reference() is not None
        now += 1
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert reference() is None

    asyncio.run(idle())
