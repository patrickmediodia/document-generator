"""Checks how the sign-in chooser routes a browser to the provider."""

import urllib.parse

from fastapi import testclient
import pytest

from app import api_models
from authentication import provider


@pytest.fixture(autouse=True)
def _chooser(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCGEN_SIGN_IN_CHOOSER", "authentik")


def test_session(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Tells the page to offer a choice, signed out and signed in."""
    assert site.get("/api/session").json() == {
        "sign_in": True,
        "person": None,
        "sign_in_chooser": True,
    }
    assert issuer.login(site, "local") == "/"
    session = api_models.Session.model_validate_json(
        site.get("/api/session").content
    )
    assert session.person
    assert session.sign_in_chooser


def test_without_method(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Sends the bare link to the page without touching the provider."""
    issuer.unavailable = True
    response = site.get("/api/session/login")
    assert response.status_code == 303
    assert response.headers["location"] == "/sign-in"
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("method", ["microsoft", "local"])
def test_method(
    method: str, site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Tells the provider which way the person chose, then signs them in."""
    response = site.get(f"/api/session/login?method={method}&studio_entry=x")
    query = urllib.parse.urlsplit(response.headers["location"]).query
    assert urllib.parse.parse_qs(query)["studio_entry"] == [method]
    assert issuer.login(site, method) == "/"
    assert site.get("/api/session").json()["person"]


@pytest.mark.parametrize(
    "query",
    [
        "method=bogus",
        "method=",
        "method",
        "method=Local",
        "method=local&method=local",
        "method=microsoft&method=local",
    ],
)
def test_wrong_method(
    query: str, site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Starts no sign-in and keeps the session that the browser has."""
    assert issuer.login(site, "local") == "/"
    response = site.get("/api/session/login?" + query)
    assert response.status_code == 303
    assert response.headers["location"] == "/?sign_in=failed"
    assert "set-cookie" not in response.headers
    assert site.get("/api/session").json()["person"]


def test_provider_down(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Reports the outage only once a way has been chosen."""
    issuer.unavailable = True
    response = site.get("/api/session/login?method=microsoft")
    assert response.headers["location"] == "/?sign_in=unavailable"
